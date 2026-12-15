# Zotero Agent Bridge

A small bootstrapped Zotero 7+ plugin (tested end to end on Zotero 10.0.7 and 10.0.8 / Gecko 140) that lets local agents add
a paper by DOI and fetch its PDF without anyone clicking in Zotero.

It adds endpoints to Zotero's own connector HTTP server (port 23119). That server listens on the loopback
interface only and Zotero rejects any `Host` header other than `localhost`, `127.0.0.1` or `[::1]`.

| Method | Path | Body | Does |
|---|---|---|---|
| GET | `/agent-bridge/ping` | | Reports plugin and Zotero versions, and whether the sent token is valid |
| POST | `/agent-bridge/add-doi` | `{"doi": "...", "collection": "optional", "pdf": true}` | "Add Item by Identifier" for the DOI into the collection (default `Agent imports`, created if missing), then "Find Available PDF" |
| POST | `/agent-bridge/attach-file` | `{"key", "path", "sourceURL"?}` | Imports a local PDF (checked for `%PDF-`) as a stored child attachment; the item is not modified |
| POST | `/agent-bridge/save-from-page` | `{"key", "url"?}` | Opens the article page in Zotero's invisible browser (no window), reads `citation_pdf_url`, downloads and attaches it |
| POST | `/agent-bridge/import-ris` | `{"path", "collection", "linkFiles"?}` | Imports a RIS file into an existing collection (404 if missing or ambiguous); `L1` file links become linked files (no copy) unless `linkFiles` is false (0.4.0) |
| POST | `/agent-bridge/merge` | `{"masterKey", "otherKeys": [...]}` | Zotero's own `Zotero.Items.merge`: collections, tags and child items move to the master, the others go to the trash (0.4.0) |
| POST | `/agent-bridge/quit` | `{}` | Quits Zotero, only when it runs headless (409 otherwise) |
| POST | `/agent-bridge/find-pdf` | `{"key": "ABCD1234"}` | Runs "Find Available PDF" again for an existing item (a child key is mapped to its parent) |

Every POST needs the header `X-Agent-Bridge-Token: <token>`. On first start the plugin writes a random 256-bit token
to `<Zotero data dir>/agent-bridge-token.txt` and reuses it afterwards. Browser requests are additionally blocked by
Zotero itself (requests with a `Mozilla/` user agent or an `Origin` header are dropped).

Replies are JSON: `key`, `title`, `year`, `doi`, `created` / `existing`, `pdfAttached`, `pdfPath` (absolute path in
`<data dir>/storage/<attachmentKey>/`), `attachments`, `pdfLookup` (`tried`, `attached`, `reason`).

The plugin never deletes or edits existing items, except through the explicit `merge` endpoint. If the DOI is already in the library, `add-doi` returns that item
unchanged (`existing: true`); call `find-pdf` to try for a PDF on it, which only adds a child attachment.

## Files

- `src/manifest.json`, `src/bootstrap.js`: the plugin (no build toolchain).
- `build.py`: zips `src/` into `dist/agent-bridge.xpi` (`python -I -X utf8 build.py`). `dist/` is git-ignored.
- `zbridge.py`: stdlib-only client.

## Client

```
python -I -X utf8 zbridge.py ping
python -I -X utf8 zbridge.py add-doi 10.1038/s41586-020-2649-2 [--collection NAME] [--no-pdf]
python -I -X utf8 zbridge.py find-pdf ABCD1234
python -I -X utf8 zbridge.py import-ris refs.ris --collection NAME [--copy-files]
python -I -X utf8 zbridge.py merge MASTERKEY OTHERKEY [OTHERKEY ...]
python -I -X utf8 zbridge.py fetch 10.1038/s41586-020-2649-2 [--collection NAME] [--no-vpn-prompt]
python -I -X utf8 zbridge.py ensure-vpn [seconds]
python -I -X utf8 zbridge.py ensure-running [--windowed]
python -I -X utf8 zbridge.py stop
python -I -X utf8 zbridge.py guard [seconds]
```

Exit codes: 0 ok, 1 request failed, 2 Zotero not running ("open Zotero, then retry"), 3 add-on missing or disabled,
4 token missing or rejected, 5 `fetch` found no PDF, 6 VPN not connected (`ensure-vpn`, or `fetch` when the VPN wait timed out). `add-doi` and `find-pdf` wait up to 300 s.

`ensure-running` (Windows) is the only sanctioned way for an agent to open Zotero. If port 23119 does not answer it
starts Zotero **headless** (`--headless` plus `MOZ_HEADLESS=1`): no window is ever created, and the connector server
and the add-on work as usual (tested on Zotero 10.0.8 in a scratch profile). While a headless Zotero runs, the user
cannot open the Zotero window (a double-click is forwarded to the headless instance); `stop` quits it, and the
add-on refuses `stop` for a Zotero that is not headless. `--windowed` gives a normal start with `SW_SHOWMINNOACTIVE`
instead. Gecko's `-silent` flag is not used: the connector server did not come up with it. The focus guard watches every
`zotero.exe` process, not one PID, so it keeps working across a self-update restart (the updater starts a new
process).

In both modes, and during every `add-doi` / `find-pdf` call, a focus guard polls every 100 ms: every visible
top-level window of any `zotero.exe` process (main window, dialogs, update or add-on prompts, owned or not) that is
not minimized gets `ShowWindow(SW_SHOWMINNOACTIVE)`, and when the foreground becomes a Zotero window the focus goes
back to the last non-Zotero window (`SetForegroundWindow`, then the `AttachThreadInput` trick). `ensure-running`
guards for 60 s from launch, plus 20 s after the server answers. The JSON gets `foregroundBefore`,
`foregroundAfter`, `zoteroEverForeground`, `zoteroEverVisibleUnminimized` and a timestamped `log` of every
foreground change and intervention (`focusGuard` in `add-doi` / `find-pdf` replies). `guard` only runs the guard.
Nothing guards Zotero between agent calls: a windowed Zotero can still raise its own windows later (for example an
update prompt); headless mode avoids that.

### `fetch`: automated PDF retrieval (legal sources only)

`fetch <doi>` runs every tier until one gives a verified PDF and reports each tier's outcome as JSON:

1. **Zotero**: `add-doi` (Add Item by Identifier + Find Available PDF); for an existing item, `find-pdf`.
2. **Open copies**, in order: Unpaywall (generic contact address `unpaywall_01@example.com`, never the user's),
   Europe PMC / PubMed Central, Semantic Scholar `openAccessPdf`, OpenAlex locations, CORE (needs an API key),
   arXiv / bioRxiv / medRxiv. A download counts only if it starts with `%PDF-`, is over 20 kB, and contains the DOI
   or at least 60 % of the title words (stdlib text extraction). It is attached with `attach-file`.
3. **Institutional access**: the route is set per machine in `%LOCALAPPDATA%\zbridge\config.json` (outside this
   repository): `institution`, `vpn_adapter_match` (regex on the network adapter description, e.g. `Fortinet`),
   optional `vpn_client_exe`, `wiley_tdm_token`, `elsevier_api_key`, `core_api_key`, `semantic_scholar_api_key`. Access on the VPN is IP-based.
   `ensure-vpn` (called by `fetch` only when no PDF came from Zotero or the open copies) checks the adapter; if it is
   down it opens the FortiClient window in front (found via %ProgramFiles% or the uninstall registry), prints
   "FortiClient opened: please connect the VPN; waiting up to 5 min", and polls every 3 s. The user types their
   own credentials; the bridge never reads, stores or types them, and never disconnects the VPN. When the VPN is
   up, `fetch` continues by itself: (a) Zotero's Find Available PDF again, (b) `save-from-page`, (c) the
   publisher text-and-data-mining links registered at Crossref with the publisher's token. On timeout it reports
   "VPN not connected; paywalled PDF skipped" and exits 6. `--no-vpn-prompt` skips the window.
   Shadow libraries are blocked by host name.

Where the optional keys come from (all free; each needs a one-time sign-up by the user):
- `wiley_tdm_token`: Wiley text-and-data-mining page, onlinelibrary.wiley.com/library-info/resources/text-and-datamining
  (signed in to Wiley Online Library). Entitlement is by the institution's IP, so the VPN must be up.
- `elsevier_api_key`: dev.elsevier.com ("I want an API key"). Full text needs the institution's IP as well.
- Springer Nature: no key; its Crossref PDF links work over the institution's IP.
- `core_api_key`: core.ac.uk/services/api (register for an API key).
- `semantic_scholar_api_key`: semanticscholar.org/product/api (API key request form); without it requests hit 429.

PDF location: an add-on that moves attachments to a synced folder may relocate the file right after import, so
`fetch` reads the final path back from Zotero; always use `pdfPath` from the reply.

Downloads wait in `%LOCALAPPDATA%\zbridge\downloads` until attached. Known limit, measured 2026-11: journals behind a
Cloudflare bot check (for example Oxford Academic, Cell Press) refuse scripted and invisible-browser access even from
an entitled network; the bridge does not try to get around bot checks. Such a journal needs a publisher token
(Wiley TDM: free for subscribers, registered once on the publisher site) or a browser save.

Environment overrides: `ZBRIDGE_PORT`, `ZBRIDGE_TOKEN_FILE`, `ZOTERO_DATA_DIR`, `ZOTERO_EXE`, and for tests
`ZOTERO_PROFILE_DIR` (start with `-no-remote -profile <dir>`). Without them the data
dir is read from the Zotero profile's `prefs.js` (`extensions.zotero.dataDir` when `useDataDir` is true), else
`%USERPROFILE%\Zotero`.

## Pending steps (for the next agent, only while the user has closed Zotero)

Never close Zotero yourself. Check the process list first (`zotero.exe` absent).

1. Install add-on 0.4.0: copy `dist/agent-bridge.xpi` over
   `%APPDATA%\Zotero\Zotero\Profiles\<profile>\extensions\zotero-agent-bridge@localhost.xpi`. <!-- pii-allow -->
2. Undo the temporary pref: in that profile's `prefs.js`, set `extensions.autoDisableScopes` back to 15 (or delete
   the `user_pref("extensions.autoDisableScopes", 14);` line; 15 is Zotero's default). A backup of the original
   `prefs.js` was made next to it before the change.
3. On the next start (`zbridge.py ensure-running`), confirm with `zbridge.py ping` that the add-on still answers and
   reports version 0.4.0: an add-on already accepted stays enabled when the pref is restored.

## Install

Only while Zotero is closed.

Sideload: copy `dist/agent-bridge.xpi` to
`%APPDATA%\Zotero\Zotero\Profiles\<profile>\extensions\zotero-agent-bridge@localhost.xpi`. <!-- pii-allow -->
Zotero sets `extensions.autoDisableScopes = 15`, so a sideloaded add-on starts **disabled**. Either add
`user_pref("extensions.autoDisableScopes", 14);` to the profile's `prefs.js` before the first start (back it up
first; 14 stops auto-disabling add-ons dropped into the profile folder only), or enable it once by hand:

1. Open Zotero.
2. Menu **Tools > Plugins**.
3. Find **Agent Bridge** in the list and click its **Enable** toggle (or the "..." menu > Enable).

If it is not listed: in **Tools > Plugins**, click the gear icon > **Install Plugin From File...**, pick
`dist/agent-bridge.xpi`, confirm **Install**. Unsigned add-ons are allowed (`xpinstall.signatures.required` is false
in Zotero).

Check: `python -I -X utf8 zbridge.py ping` prints `"ok": true` and `"tokenValid": true`.

## Limits

- Zotero must be running.
- Paywalled PDFs need the institutional route (VPN up) and a publisher that allows non-browser access or a
  publisher token; see `fetch`.
- `update_url` in the manifest is a placeholder (Zotero requires the field); update checks for this add-on fail
  silently.
