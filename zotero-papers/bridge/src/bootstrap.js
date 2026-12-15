/* Agent Bridge: a bootstrapped Zotero 7+ plugin.
 *
 * Registers endpoints on Zotero's built-in connector HTTP server
 * (port 23119; httpd.js binds the loopback interface only, and Zotero rejects
 * any Host header that is not localhost / 127.0.0.1 / [::1]).
 *
 *   GET  /agent-bridge/ping                      -> {ok, plugin, zotero, tokenValid}
 *   POST /agent-bridge/add-doi  {doi, collection?} -> add item by DOI + find PDF
 *   POST /agent-bridge/find-pdf {key}              -> retry PDF lookup for an item
 *   POST /agent-bridge/attach-file {key, path}     -> import a local PDF as a stored child attachment
 *   POST /agent-bridge/save-from-page {key, url?}  -> open the article page in Zotero's invisible
 *                                                     browser, read citation_pdf_url, download it
 *   POST /agent-bridge/import-ris {path, collection, linkFiles?} -> import a RIS file into an EXISTING
 *                                                     collection; L1 file links become linked files
 *   POST /agent-bridge/merge {masterKey, otherKeys[]} -> Zotero's own merge (others go to the trash)
 *   POST /agent-bridge/quit                        -> quit Zotero, ONLY when it runs headless
 *                                                     (started by an agent); refused otherwise
 *
 * Every POST needs header "X-Agent-Bridge-Token: <token>", where <token> is the
 * content of <Zotero data dir>/agent-bridge-token.txt (written on first start).
 *
 * The plugin never deletes or edits existing items, except through the explicit `merge` endpoint
 * (Zotero's own merge; the merged-away items go to the trash). Otherwise it only creates new items,
 * new child attachments (PDFs) and, if missing, the target collection.
 */

var AgentBridge = {
  id: null,
  version: null,
  token: null,
  tokenPath: null,
  PREFIX: "/agent-bridge/",
  DEFAULT_COLLECTION: "Agent imports",
  registered: [],

  log(msg) {
    Zotero.debug("Agent Bridge: " + msg);
  },

  randomToken() {
    // `crypto` is one of the wantGlobalProperties of Zotero's plugin sandbox (plugins.js)
    let bytes = new Uint8Array(32);
    crypto.getRandomValues(bytes);
    return Array.from(bytes, b => ("0" + b.toString(16)).slice(-2)).join("");
  },

  async initToken() {
    this.tokenPath = PathUtils.join(Zotero.DataDirectory.dir, "agent-bridge-token.txt");
    let existing = null;
    try {
      if (await IOUtils.exists(this.tokenPath)) {
        existing = (await IOUtils.readUTF8(this.tokenPath)).trim();
      }
    }
    catch (e) {
      Zotero.logError(e);
    }
    if (existing && /^[0-9a-f]{32,}$/i.test(existing)) {
      this.token = existing;
      return;
    }
    this.token = this.randomToken();
    await IOUtils.writeUTF8(this.tokenPath, this.token + "\n");
    this.log("wrote new token file " + this.tokenPath);
  },

  checkToken(headers) {
    let given = (headers && headers["x-agent-bridge-token"]) || "";
    given = String(given).trim();
    let want = this.token || "";
    if (!want || given.length !== want.length) return false;
    // Constant-time comparison
    let diff = 0;
    for (let i = 0; i < want.length; i++) {
      diff |= want.charCodeAt(i) ^ given.charCodeAt(i);
    }
    return diff === 0;
  },

  json(status, obj) {
    return [status, "application/json", JSON.stringify(obj)];
  },

  // ---------- item helpers ----------

  yearOf(item) {
    try {
      let mp = item.getField("date", true, true) || "";
      let y = mp.substr(0, 4);
      return /^\d{4}$/.test(y) && y !== "0000" ? parseInt(y, 10) : null;
    }
    catch (e) {
      return null;
    }
  },

  async fileAttachments(item) {
    let out = [];
    for (let id of item.getAttachments()) {
      let att = Zotero.Items.get(id);
      if (!att || !att.isFileAttachment()) continue;
      let path = null;
      try {
        path = await att.getFilePathAsync();
      }
      catch (e) {}
      out.push({
        key: att.key,
        contentType: att.attachmentContentType || null,
        title: att.getField("title") || null,
        path: path || null,
        exists: !!path,
      });
    }
    return out;
  },

  async describe(item, extra = {}) {
    let files = await this.fileAttachments(item);
    let pdf = files.find(f => f.contentType === "application/pdf" && f.exists) || null;
    return Object.assign({
      ok: true,
      key: item.key,
      itemID: item.id,
      libraryID: item.libraryID,
      itemType: Zotero.ItemTypes.getName(item.itemTypeID),
      title: item.getField("title") || null,
      year: this.yearOf(item),
      doi: item.getField("DOI") || item.getExtraField("DOI") || null,
      pdfAttached: !!pdf,
      pdfPath: pdf ? pdf.path : null,
      attachments: files,
    }, extra);
  },

  findExistingByDOI(libraryID, doi) {
    // Read-only lookup: exact DOI match, case-insensitive (DOIs are case-insensitive).
    let s = new Zotero.Search();
    s.libraryID = libraryID;
    s.addCondition("DOI", "is", doi);
    s.addCondition("deleted", "false");
    return s.search().then(async (ids) => {
      let items = Zotero.Items.get(ids).filter(i => i.isRegularItem());
      if (items.length) return items[0];
      // Fallback: case-insensitive compare over "contains" hits
      let s2 = new Zotero.Search();
      s2.libraryID = libraryID;
      s2.addCondition("DOI", "contains", doi);
      s2.addCondition("deleted", "false");
      let ids2 = await s2.search();
      let lc = doi.toLowerCase();
      return Zotero.Items.get(ids2).find(
        i => i.isRegularItem() && (i.getField("DOI") || "").toLowerCase() === lc
      ) || null;
    });
  },

  async getOrCreateCollection(libraryID, name) {
    let cols = Zotero.Collections.getByLibrary(libraryID, true) || [];
    let hit = cols.find(c => !c.deleted && c.name === name);
    if (hit) return hit;
    let c = new Zotero.Collection({ libraryID, name });
    await c.saveTx();
    this.log("created collection " + name);
    return c;
  },

  async attachPDF(item) {
    // Same logic as "Find Available PDF": DOI -> Unpaywall/open access, URL, custom resolvers.
    // Returns {tried, attached, error}
    let has = item.numFileAttachmentsWithContentType
      ? item.numFileAttachmentsWithContentType("application/pdf") > 0
      : false;
    if (has) return { tried: false, attached: true, reason: "already has a PDF" };
    if (!Zotero.Attachments.canFindFileForItem(item)) {
      return { tried: false, attached: false, reason: "item has no DOI/URL or already has a full-text file" };
    }
    try {
      let fn = Zotero.Attachments.addAvailableFile || Zotero.Attachments.addAvailablePDF;
      let att = await fn.call(Zotero.Attachments, item);
      return { tried: true, attached: !!att, reason: att ? null : "no open/accessible PDF found" };
    }
    catch (e) {
      Zotero.logError(e);
      return { tried: true, attached: false, reason: "error: " + (e && e.message || e) };
    }
  },

  // ---------- endpoint logic ----------

  isHeadless() {
    try {
      return Services.env.get("MOZ_HEADLESS") === "1";
    }
    catch (e) {
      return false;
    }
  },

  async quit(req) {
    // Never close a Zotero the user can see: only a headless instance started by an agent.
    if (!this.isHeadless()) {
      return this.json(409, { ok: false, error: "Zotero is not headless; refusing to quit the user's Zotero" });
    }
    setTimeout(() => Zotero.Utilities.Internal.quit(), 500);
    return this.json(200, { ok: true, quitting: true });
  },

  async ping(req) {
    return this.json(200, {
      ok: true,
      plugin: this.id,
      version: this.version,
      zotero: Zotero.version,
      headless: this.isHeadless(),
      tokenValid: this.checkToken(req.headers),
      tokenFile: this.tokenPath,
    });
  },

  async addDOI(req) {
    let data = req.data || {};
    let raw = typeof data.doi === "string" ? data.doi : "";
    let doi = Zotero.Utilities.cleanDOI(raw);
    if (!doi) return this.json(400, { ok: false, error: "invalid or missing doi", input: raw });
    let libraryID = Zotero.Libraries.userLibraryID;
    let collName = (typeof data.collection === "string" && data.collection.trim())
      ? data.collection.trim() : this.DEFAULT_COLLECTION;
    let wantPDF = data.pdf !== false;

    await Zotero.Schema.schemaUpdatePromise;

    let existing = await this.findExistingByDOI(libraryID, doi);
    if (existing) {
      // Do not modify existing items. Report them; the agent can call find-pdf explicitly.
      return this.json(200, await this.describe(existing, { existing: true, created: false, pdfLookup: null }));
    }

    let coll = await this.getOrCreateCollection(libraryID, collName);

    let translate = new Zotero.Translate.Search();
    translate.setIdentifier({ DOI: doi });
    let translators = await translate.getTranslators();
    if (!translators || !translators.length) {
      return this.json(502, { ok: false, error: "no translator available for DOI", doi });
    }
    translate.setTranslator(translators);
    let items;
    try {
      items = await translate.translate({
        libraryID,
        collections: [coll.id],
        saveAttachments: true,
      });
    }
    catch (e) {
      Zotero.logError(e);
      return this.json(502, { ok: false, error: "DOI lookup failed: " + (e && e.message || e), doi });
    }
    let item = (items || []).find(i => i && i.isRegularItem && i.isRegularItem());
    if (!item) return this.json(502, { ok: false, error: "DOI lookup returned no item", doi });

    let pdfLookup = wantPDF ? await this.attachPDF(item) : { tried: false, attached: false, reason: "pdf=false" };
    return this.json(200, await this.describe(item, {
      existing: false, created: true, collection: collName, pdfLookup,
    }));
  },

  async findPDF(req) {
    let data = req.data || {};
    let key = typeof data.key === "string" ? data.key.trim().toUpperCase() : "";
    if (!/^[A-Z0-9]{8}$/.test(key)) return this.json(400, { ok: false, error: "invalid or missing key" });
    let libraryID = Zotero.Libraries.userLibraryID;
    let item = Zotero.Items.getByLibraryAndKey(libraryID, key);
    if (!item) return this.json(404, { ok: false, error: "no item with key " + key });
    if (!item.isRegularItem() && item.parentItem) item = item.parentItem;
    if (!item.isRegularItem()) return this.json(400, { ok: false, error: "not a regular item" });
    let pdfLookup = await this.attachPDF(item);
    return this.json(200, await this.describe(item, { existing: true, created: false, pdfLookup }));
  },

  async attachFile(req) {
    // Adds a stored copy of a local PDF under an existing regular item. The item itself is not modified.
    let data = req.data || {};
    let key = typeof data.key === "string" ? data.key.trim().toUpperCase() : "";
    let path = typeof data.path === "string" ? data.path : "";
    if (!/^[A-Z0-9]{8}$/.test(key)) return this.json(400, { ok: false, error: "invalid or missing key" });
    if (!path || !PathUtils.isAbsolute(path)) return this.json(400, { ok: false, error: "path must be absolute" });
    if (!(await IOUtils.exists(path))) return this.json(404, { ok: false, error: "file not found", path });
    let head = await IOUtils.read(path, { maxBytes: 5 });
    if (String.fromCharCode(...head) !== "%PDF-") {
      return this.json(400, { ok: false, error: "not a PDF (missing %PDF- header)", path });
    }
    let item = Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, key);
    if (!item) return this.json(404, { ok: false, error: "no item with key " + key });
    if (!item.isRegularItem() && item.parentItem) item = item.parentItem;
    if (!item.isRegularItem()) return this.json(400, { ok: false, error: "not a regular item" });
    let att = await Zotero.Attachments.importFromFile({
      file: path,
      parentItemID: item.id,
      contentType: "application/pdf",
      title: typeof data.title === "string" && data.title ? data.title : "Full Text PDF",
    });
    // Remember where the copy came from in the attachment's own URL field (the parent is untouched).
    if (typeof data.sourceURL === "string" && /^https?:\/\//.test(data.sourceURL)) {
      att.setField("url", data.sourceURL);
      await att.saveTx();
    }
    return this.json(200, await this.describe(item, { existing: true, created: false, attachedKey: att.key }));
  },

  async saveFromPage(req) {
    // Uses Zotero's own invisible browser (HiddenBrowser: no window, no focus) with the network's
    // institutional entitlement. Reads the page's citation_pdf_url, downloads it, verifies it is a
    // PDF and stores it under the item. Never modifies the item itself.
    let data = req.data || {};
    let key = typeof data.key === "string" ? data.key.trim().toUpperCase() : "";
    if (!/^[A-Z0-9]{8}$/.test(key)) return this.json(400, { ok: false, error: "invalid or missing key" });
    let item = Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, key);
    if (!item) return this.json(404, { ok: false, error: "no item with key " + key });
    if (!item.isRegularItem() && item.parentItem) item = item.parentItem;
    let doi = item.getField("DOI") || item.getExtraField("DOI");
    let url = typeof data.url === "string" && /^https?:\/\//.test(data.url) ? data.url
      : (doi ? "https://doi.org/" + doi : item.getField("url"));
    if (!url) return this.json(400, { ok: false, error: "item has no DOI or URL" });
    if (item.numFileAttachmentsWithContentType("application/pdf") > 0) {
      return this.json(200, await this.describe(item, { pageLookup: { tried: false, reason: "already has a PDF" } }));
    }

    const { HiddenBrowser } = ChromeUtils.importESModule("chrome://zotero/content/HiddenBrowser.mjs");
    let browser = new HiddenBrowser({ docShell: { allowImages: true } });
    let info = { tried: true, pageURL: url };
    try {
      await browser.load(url, { requireSuccessfulStatus: false });
      let html = "", title = "";
      for (let i = 0; i < 20; i++) {
        let d = await browser.getPageData(["title", "documentHTML"]);
        title = d.title || "";
        html = d.documentHTML || "";
        if (!/just a moment|attention required|checking your browser|verify you are human/i.test(title)) break;
        await Zotero.Promise.delay(1500);
      }
      info.pageTitle = title.slice(0, 200);
      try { info.finalURL = browser.currentURI.spec; } catch (e) {}
      let m = html.match(/<meta[^>]+name=["']citation_pdf_url["'][^>]*content=["']([^"']+)["']/i)
        || html.match(/<meta[^>]+content=["']([^"']+)["'][^>]*name=["']citation_pdf_url["']/i);
      if (!m) {
        info.reason = /just a moment|attention required/i.test(title)
          ? "bot check did not clear in the invisible browser" : "page has no citation_pdf_url";
        return this.json(200, await this.describe(item, { pageLookup: info }));
      }
      let pdfURL = m[1].replace(/&amp;/g, "&");
      info.pdfURL = pdfURL;
      let tmp = PathUtils.join(Zotero.getTempDirectory().path, "agent-bridge-" + Date.now() + ".pdf");
      try {
        await Zotero.Attachments.downloadFile(pdfURL, tmp, { referrer: info.finalURL || url, enforceFileType: true });
      }
      catch (e) {
        info.reason = "download failed: " + (e && e.message || e);
        return this.json(200, await this.describe(item, { pageLookup: info }));
      }
      let head = await IOUtils.read(tmp, { maxBytes: 5 });
      if (String.fromCharCode(...head) !== "%PDF-") {
        info.reason = "download was not a PDF (no access?)";
        await IOUtils.remove(tmp, { ignoreAbsent: true });
        return this.json(200, await this.describe(item, { pageLookup: info }));
      }
      let att = await Zotero.Attachments.importFromFile({
        file: tmp, parentItemID: item.id, contentType: "application/pdf", title: "Full Text PDF",
      });
      att.setField("url", pdfURL);
      await att.saveTx();
      await IOUtils.remove(tmp, { ignoreAbsent: true });
      info.attachedKey = att.key;
      return this.json(200, await this.describe(item, { pageLookup: info }));
    }
    finally {
      browser.destroy();
    }
  },

  async importRIS(req) {
    // Imports a RIS file with Zotero's own RIS translator into an existing collection.
    // linkFiles (default true): file links (L1) become linked files, no copy into storage.
    let data = req.data || {};
    let path = typeof data.path === "string" ? data.path : "";
    let collName = typeof data.collection === "string" ? data.collection.trim() : "";
    if (!path || !PathUtils.isAbsolute(path)) return this.json(400, { ok: false, error: "path must be absolute" });
    if (!collName) return this.json(400, { ok: false, error: "collection is required" });
    if (!(await IOUtils.exists(path))) return this.json(404, { ok: false, error: "file not found", path });
    let libraryID = Zotero.Libraries.userLibraryID;
    await Zotero.Schema.schemaUpdatePromise;
    let cols = (Zotero.Collections.getByLibrary(libraryID, true) || []).filter(c => !c.deleted && c.name === collName);
    if (cols.length !== 1) {
      return this.json(404, { ok: false, error: cols.length ? "collection name is ambiguous" : "collection not found" });
    }
    let coll = cols[0];
    let translate = new Zotero.Translate.Import();
    translate.setLocation(Zotero.File.pathToFile(path));
    let translators = await translate.getTranslators();
    if (!translators || !translators.length) return this.json(502, { ok: false, error: "no import translator for this file" });
    translate.setTranslator(translators[0]);
    let items;
    try {
      items = await translate.translate({ libraryID, collections: [coll.id], linkFiles: data.linkFiles !== false });
    }
    catch (e) {
      Zotero.logError(e);
      return this.json(502, { ok: false, error: "import failed: " + (e && e.message || e) });
    }
    let described = [];
    for (let it of items || []) {
      if (it && it.isRegularItem && it.isRegularItem()) described.push(await this.describe(it));
    }
    return this.json(200, { ok: true, imported: described.length, collection: collName, translator: translators[0].label, items: described });
  },

  async merge(req) {
    // Zotero's own merge (Zotero.Items.merge): master keeps its fields, gains the others' collections,
    // tags, relations and child items; the others are moved to the trash.
    let data = req.data || {};
    let norm = k => (typeof k === "string" ? k.trim().toUpperCase() : "");
    let masterKey = norm(data.masterKey);
    let otherKeys = Array.isArray(data.otherKeys) ? data.otherKeys.map(norm) : [];
    if (!/^[A-Z0-9]{8}$/.test(masterKey) || !otherKeys.length || !otherKeys.every(k => /^[A-Z0-9]{8}$/.test(k))) {
      return this.json(400, { ok: false, error: "masterKey and otherKeys (8-char keys) are required" });
    }
    if (otherKeys.includes(masterKey)) return this.json(400, { ok: false, error: "master is also in otherKeys" });
    let libraryID = Zotero.Libraries.userLibraryID;
    let master = Zotero.Items.getByLibraryAndKey(libraryID, masterKey);
    let others = otherKeys.map(k => Zotero.Items.getByLibraryAndKey(libraryID, k));
    if (!master || others.some(i => !i)) return this.json(404, { ok: false, error: "item not found" });
    if ([master, ...others].some(i => !i.isRegularItem() || i.deleted)) {
      return this.json(400, { ok: false, error: "all items must be regular, non-deleted items" });
    }
    if (typeof Zotero.Items.merge !== "function") return this.json(501, { ok: false, error: "Zotero.Items.merge not available" });
    await Zotero.Items.merge(master, others);
    return this.json(200, await this.describe(master, {
      merged: otherKeys,
      collections: master.getCollections().map(id => Zotero.Collections.get(id).key),
      trashed: others.map(i => ({ key: i.key, deleted: !!i.deleted })),
    }));
  },

  // ---------- registration ----------

  makeEndpoint(methods, handler, needsToken) {
    let self = this;
    let Endpoint = function () {};
    Endpoint.prototype = {
      supportedMethods: methods,
      supportedDataTypes: ["application/json"],
      // single-parameter init: Zotero passes {method, pathname, headers, data, ...}
      init: async function (req) {
        try {
          if (needsToken && !self.checkToken(req.headers)) {
            return self.json(403, { ok: false, error: "missing or wrong X-Agent-Bridge-Token" });
          }
          return await handler.call(self, req);
        }
        catch (e) {
          Zotero.logError(e);
          return self.json(500, { ok: false, error: String(e && e.message || e) });
        }
      },
    };
    return Endpoint;
  },

  register() {
    let eps = {
      "ping": this.makeEndpoint(["GET"], this.ping, false),
      "add-doi": this.makeEndpoint(["POST"], this.addDOI, true),
      "find-pdf": this.makeEndpoint(["POST"], this.findPDF, true),
      "quit": this.makeEndpoint(["POST"], this.quit, true),
      "attach-file": this.makeEndpoint(["POST"], this.attachFile, true),
      "save-from-page": this.makeEndpoint(["POST"], this.saveFromPage, true),
      "import-ris": this.makeEndpoint(["POST"], this.importRIS, true),
      "merge": this.makeEndpoint(["POST"], this.merge, true),
    };
    for (let [name, ep] of Object.entries(eps)) {
      let path = this.PREFIX + name;
      Zotero.Server.Endpoints[path] = ep;
      this.registered.push(path);
    }
    this.log("registered " + this.registered.join(", "));
  },

  unregister() {
    for (let path of this.registered) {
      delete Zotero.Server.Endpoints[path];
    }
    this.registered = [];
  },
};

function install() {}

async function startup({ id, version, rootURI }, reason) {
  await Zotero.initializationPromise;
  AgentBridge.id = id;
  AgentBridge.version = version;
  await AgentBridge.initToken();
  AgentBridge.register();
}

function shutdown(data, reason) {
  if (reason === APP_SHUTDOWN) return;
  AgentBridge.unregister();
}

function uninstall() {}
