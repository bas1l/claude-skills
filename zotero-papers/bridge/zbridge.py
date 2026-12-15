"""Client for the Zotero "Agent Bridge" add-on (stdlib only).

Run with:  python -I -X utf8 zbridge.py <command> [args]

Commands
  ping                    Check Zotero and the add-on; prints JSON.
  add-doi <doi> [--collection NAME] [--no-pdf]
                          Add a paper by DOI (into "Agent imports" by default) and run
                          Find Available PDF. Prints JSON with key, title, year, pdfPath.
  find-pdf <key>          Retry the PDF lookup for an existing item (8-char item key).
  ensure-vpn [seconds]    If the institutional VPN (local config) is down, open FortiClient in
                          front and poll every 3 s for the user to connect (default 300 s). Exit 6: not up.
  fetch <doi> [--collection NAME] [--no-vpn-prompt]
                          add-doi + Zotero's lookup, then open copies (Unpaywall, Europe PMC/PMC,
                          Semantic Scholar, OpenAlex, CORE, arXiv/bioRxiv/medRxiv), then the
                          institutional route; attaches the first verified PDF. Exit 5: no PDF.
  import-ris <file.ris> --collection NAME [--copy-files]
                          Import a RIS file into an existing collection; L1 file links become
                          linked files (no copy) unless --copy-files (add-on 0.4.0).
  merge <masterKey> <otherKey> [<otherKey> ...]
                          Zotero's own merge: others are merged into master and trashed (add-on 0.4.0).
  ensure-running [--windowed]
                          If Zotero is not running, start it HEADLESS (no window at all), or
                          with --windowed minimized and guarded; wait until the add-on answers.
  stop                    Quit Zotero if it runs headless (refused for a visible Zotero).
  guard [seconds]         Only guard (minimize Zotero windows, keep focus) and log, default 60 s.

Exit codes: 0 ok, 1 request failed, 2 Zotero not running, 3 add-on not installed/enabled,
4 token missing or rejected.

Environment overrides
  ZBRIDGE_PORT        default 23119
  ZBRIDGE_TOKEN_FILE  default <Zotero data dir>/agent-bridge-token.txt
  ZOTERO_DATA_DIR     default: read from the Zotero profile prefs, else %USERPROFILE%/Zotero
  ZOTERO_EXE          default: %ProgramFiles%/Zotero/zotero.exe or %LOCALAPPDATA%/Zotero/zotero.exe
  ZOTERO_PROFILE_DIR  tests only: start Zotero with -no-remote -profile <dir>
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

PORT = int(os.environ.get("ZBRIDGE_PORT", "23119"))
BASE = f"http://127.0.0.1:{PORT}"
NOT_RUNNING_MSG = "Zotero is not running: open Zotero, then retry (or run: zbridge.py ensure-running)."
NO_ADDON_MSG = ("Zotero is running but the Agent Bridge add-on does not answer: install or enable it "
                "(Zotero > Tools > Plugins), then retry.")

# Never route localhost traffic through a proxy.
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def out(obj, code=0):
    print(json.dumps(obj, indent=2, ensure_ascii=False))
    sys.exit(code)


# ---------- locating the data dir and token ----------

def _profile_prefs_files():
    appdata = os.environ.get("APPDATA")
    if not appdata:
        return []
    root = os.path.join(appdata, "Zotero", "Zotero")
    ini = os.path.join(root, "profiles.ini")
    files = []
    try:
        with open(ini, encoding="utf-8", errors="replace") as f:
            text = f.read()
        for block in re.split(r"\n(?=\[)", text):
            m = re.search(r"^Path=(.+)$", block, re.M)
            if not m:
                continue
            p = m.group(1).strip()
            rel = re.search(r"^IsRelative=1", block, re.M)
            full = os.path.join(root, p) if rel else p
            files.append(os.path.join(full, "prefs.js"))
    except OSError:
        pass
    return files


def data_dir():
    env = os.environ.get("ZOTERO_DATA_DIR")
    if env:
        return env
    for prefs in _profile_prefs_files():
        try:
            with open(prefs, encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError:
            continue
        use = re.search(r'user_pref\("extensions\.zotero\.useDataDir",\s*true\)', text)
        m = re.search(r'user_pref\("extensions\.zotero\.dataDir",\s*"((?:[^"\\]|\\.)*)"\)', text)
        if use and m:
            return json.loads('"' + m.group(1) + '"')
    return os.path.join(os.path.expanduser("~"), "Zotero")


def token_file():
    return os.environ.get("ZBRIDGE_TOKEN_FILE") or os.path.join(data_dir(), "agent-bridge-token.txt")


def read_token():
    path = token_file()
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return None


# ---------- HTTP ----------

def request(method, path, body=None, token=None, timeout=10):
    """Returns (status, parsed_json_or_text). Raises ConnectionError if Zotero is not listening."""
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["X-Agent-Bridge-Token"] = token
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            status, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read()
    except (urllib.error.URLError, ConnectionError, TimeoutError, OSError) as e:
        reason = getattr(e, "reason", e)
        if isinstance(reason, TimeoutError) or isinstance(e, TimeoutError):
            raise TimeoutError(str(reason))
        raise ConnectionError(str(reason))
    text = raw.decode("utf-8", errors="replace")
    try:
        return status, json.loads(text)
    except ValueError:
        return status, text


def zotero_listening():
    try:
        request("GET", "/connector/ping", timeout=3)
        return True
    except (ConnectionError, TimeoutError):
        return False


def bridge_ping(token=None):
    """Returns (state, payload); state in {"ok", "not-running", "no-addon"}."""
    try:
        status, payload = request("GET", "/agent-bridge/ping", token=token, timeout=5)
    except (ConnectionError, TimeoutError):
        return "not-running", None
    if status == 200 and isinstance(payload, dict) and payload.get("ok"):
        return "ok", payload
    return "no-addon", payload


# ---------- commands ----------

def cmd_ping():
    token = read_token()
    state, payload = bridge_ping(token)
    if state == "not-running":
        out({"ok": False, "error": NOT_RUNNING_MSG}, 2)
    if state == "no-addon":
        out({"ok": False, "error": NO_ADDON_MSG, "response": payload}, 3)
    payload["tokenFileFound"] = token is not None
    if not payload.get("tokenValid"):
        payload["warning"] = f"token missing or rejected; token file: {token_file()}"
    out(payload, 0)


class FocusGuard:
    """Keeps Zotero in the background (Windows).

    Every `step` seconds: every visible top-level window of any zotero.exe process (main window,
    dialogs, popups, owned or not) that is not minimized gets ShowWindow(SW_SHOWMINNOACTIVE); if the
    foreground window belongs to Zotero, the focus goes back to the last non-Zotero foreground window.
    Every foreground change and every intervention is logged with a timestamp (seconds since start).
    Runs inline (run()) or in a daemon thread (start()/stop()).
    """

    def __init__(self, step=0.1):
        self.step = step
        self.win = _Win() if os.name == "nt" else None
        self.t0 = time.time()
        self.log = []
        self.stats = {"zoteroWindowsSeen": 0, "zoteroEverVisibleUnminimized": False,
                      "zoteroEverForeground": False, "minimizeCalls": 0, "focusRestores": 0,
                      "focusRestoreFailures": 0}
        self._seen = set()
        self._last_fg = None
        self.user_fg = None
        self._stop = False
        self._thread = None
        if self.win:
            fg = self.win.user32.GetForegroundWindow()
            if not self.win.is_zotero(fg):
                self.user_fg = fg
            self.before = self.win.describe(fg)
        else:
            self.before = None

    def _t(self):
        return round(time.time() - self.t0, 2)

    def tick(self):
        w = self.win
        if not w:
            return
        u = w.user32
        fg = u.GetForegroundWindow()
        if fg != self._last_fg:
            self._last_fg = fg
            self.log.append({"t": self._t(), "foreground": w.describe(fg)})
        if fg and not w.is_zotero(fg):
            self.user_fg = fg
        for h in w.zotero_windows(include_owned=True):
            if int(h) not in self._seen:
                self._seen.add(int(h))
                self.stats["zoteroWindowsSeen"] += 1
                self.log.append({"t": self._t(), "zoteroWindow": w.describe(h), "minimized": bool(u.IsIconic(h))})
            if not u.IsIconic(h):
                self.stats["zoteroEverVisibleUnminimized"] = True
                u.ShowWindow(h, _Win.SW_SHOWMINNOACTIVE)
                self.stats["minimizeCalls"] += 1
                self.log.append({"t": self._t(), "minimized": int(h)})
        fg = u.GetForegroundWindow()
        if w.is_zotero(fg):
            self.stats["zoteroEverForeground"] = True
            method = w.restore_focus(self.user_fg)
            if method:
                self.stats["focusRestores"] += 1
            else:
                self.stats["focusRestoreFailures"] += 1
            self.log.append({"t": self._t(), "zoteroWasForeground": w.describe(fg), "focusRestore": method})

    def run(self, seconds, stop_when=None, check_every=0.5):
        """Guard for `seconds`; return True early when stop_when() becomes true."""
        end = time.time() + seconds
        next_check = 0.0
        while time.time() < end and not self._stop:
            self.tick()
            if stop_when and time.time() >= next_check:
                next_check = time.time() + check_every
                if stop_when():
                    return True
            time.sleep(self.step)
        return False

    def start(self):
        import threading
        if not self.win:
            return self
        self._thread = threading.Thread(target=self.run, args=(10 ** 6,), daemon=True)
        self._thread.start()
        return self

    def stop(self, linger=3.0):
        """Keep guarding `linger` more seconds (late popups), then stop."""
        if self._thread:
            time.sleep(linger)
            self._stop = True
            self._thread.join(2)

    def report(self):
        after = self.win.describe(self.win.user32.GetForegroundWindow()) if self.win else None
        r = {"foregroundBefore": self.before, "foregroundAfter": after,
             "focusUnchanged": bool(self.before and after and self.before["hwnd"] == after["hwnd"])}
        r.update(self.stats)
        r["log"] = self.log
        return r


def _post(path, body, timeout):
    token = read_token()
    state, _ = bridge_ping(token)
    if state == "not-running":
        out({"ok": False, "error": NOT_RUNNING_MSG}, 2)
    if state == "no-addon":
        out({"ok": False, "error": NO_ADDON_MSG}, 3)
    if not token:
        out({"ok": False, "error": f"token file not found: {token_file()}"}, 4)
    # Zotero work (new collection, saved items, attachments) must never bring Zotero to the front.
    guard = FocusGuard().start()

    def finish(obj, code):
        guard.stop()
        obj["focusGuard"] = guard.report()
        out(obj, code)

    try:
        status, payload = request("POST", path, body=body, token=token, timeout=timeout)
    except ConnectionError:
        finish({"ok": False, "error": NOT_RUNNING_MSG}, 2)
    except TimeoutError:
        finish({"ok": False, "error": f"no reply within {timeout} s; Zotero may still finish the job. "
                                      "Check the 'Agent imports' collection or call find-pdf later."}, 1)
    if status == 403:
        finish({"ok": False, "error": "token rejected", "response": payload}, 4)
    if not isinstance(payload, dict):
        payload = {"ok": False, "status": status, "response": payload}
    payload.setdefault("httpStatus", status)
    finish(payload, 0 if status == 200 and payload.get("ok") else 1)


def cmd_add_doi(args):
    if not args:
        out({"ok": False, "error": "usage: add-doi <doi> [--collection NAME] [--no-pdf]"}, 1)
    doi = args[0]
    body = {"doi": doi}
    rest = args[1:]
    i = 0
    while i < len(rest):
        if rest[i] == "--collection" and i + 1 < len(rest):
            body["collection"] = rest[i + 1]
            i += 2
        elif rest[i] == "--no-pdf":
            body["pdf"] = False
            i += 1
        else:
            out({"ok": False, "error": f"unknown argument: {rest[i]}"}, 1)
    _post("/agent-bridge/add-doi", body, timeout=300)


def cmd_find_pdf(args):
    if len(args) != 1:
        out({"ok": False, "error": "usage: find-pdf <key>"}, 1)
    _post("/agent-bridge/find-pdf", {"key": args[0]}, timeout=300)


# ---------- ensure-running (Windows) ----------

def _zotero_exe():
    env = os.environ.get("ZOTERO_EXE")
    cands = [env] if env else []
    for var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(var)
        if base:
            cands.append(os.path.join(base, "Zotero", "zotero.exe"))
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


class _Win:
    """Minimal user32/kernel32 wrapper (ctypes, stdlib only)."""

    SW_SHOWMINNOACTIVE = 7
    GW_OWNER = 4

    def __init__(self):
        import ctypes
        from ctypes import wintypes
        self.ctypes, self.wt = ctypes, wintypes
        u = self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        k = self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        H, D, B = wintypes.HWND, wintypes.DWORD, wintypes.BOOL
        u.GetForegroundWindow.restype = H
        for name, args, res in [
            ("IsWindowVisible", [H], B), ("IsIconic", [H], B), ("ShowWindow", [H, ctypes.c_int], B),
            ("SetForegroundWindow", [H], B), ("BringWindowToTop", [H], B), ("IsWindow", [H], B),
            ("GetWindowThreadProcessId", [H, ctypes.POINTER(D)], D), ("GetWindow", [H, ctypes.c_uint], H),
            ("GetWindowTextW", [H, wintypes.LPWSTR, ctypes.c_int], ctypes.c_int),
            ("AttachThreadInput", [D, D, B], B), ("AllowSetForegroundWindow", [D], B),
        ]:
            f = getattr(u, name)
            f.argtypes, f.restype = args, res
        k.OpenProcess.restype = wintypes.HANDLE
        k.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, D, wintypes.LPWSTR, ctypes.POINTER(D)]
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        k.GetCurrentThreadId.restype = D
        self._names = {}

    def pid_tid(self, hwnd):
        pid = self.wt.DWORD()
        tid = self.user32.GetWindowThreadProcessId(hwnd, self.ctypes.byref(pid))
        return pid.value, tid

    def image(self, pid):
        if pid in self._names:
            return self._names[pid]
        name = ""
        h = self.kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if h:
            buf = self.ctypes.create_unicode_buffer(1024)
            size = self.wt.DWORD(1024)
            if self.kernel32.QueryFullProcessImageNameW(h, 0, buf, self.ctypes.byref(size)):
                name = os.path.basename(buf.value).lower()
            self.kernel32.CloseHandle(h)
        self._names[pid] = name
        return name

    def describe(self, hwnd):
        if not hwnd:
            return None
        buf = self.ctypes.create_unicode_buffer(256)
        self.user32.GetWindowTextW(hwnd, buf, 256)
        pid, _ = self.pid_tid(hwnd)
        return {"hwnd": int(hwnd), "pid": pid, "process": self.image(pid), "title": buf.value}

    def is_zotero(self, hwnd):
        return bool(hwnd) and self.image(self.pid_tid(hwnd)[0]) == "zotero.exe"

    def zotero_windows(self, include_owned=True, only_pid=None):
        """Visible top-level windows of zotero.exe processes, including owned ones (dialogs, popups)."""
        found = []
        ctypes, wt, u = self.ctypes, self.wt, self.user32

        @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
        def cb(hwnd, _lp):
            if not u.IsWindowVisible(hwnd):
                return True
            if not include_owned and u.GetWindow(hwnd, self.GW_OWNER):
                return True
            pid = self.pid_tid(hwnd)[0]
            if (only_pid is None or pid == only_pid) and self.image(pid) == "zotero.exe":
                found.append(hwnd)
            return True

        u.EnumWindows(cb, 0)
        return found

    def restore_focus(self, target):
        """Give the focus back to `target`. Returns the method that worked, or None."""
        u, k = self.user32, self.kernel32
        if not target or not u.IsWindow(target):
            return None
        u.AllowSetForegroundWindow(0xFFFFFFFF)  # ASFW_ANY
        if u.SetForegroundWindow(target) and u.GetForegroundWindow() == target:
            return "SetForegroundWindow"
        # AttachThreadInput trick: share input state with the current foreground thread
        fg = u.GetForegroundWindow()
        me = k.GetCurrentThreadId()
        fg_tid = self.pid_tid(fg)[1] if fg else 0
        tgt_tid = self.pid_tid(target)[1]
        attached = []
        for tid in {fg_tid, tgt_tid}:
            if tid and tid != me and u.AttachThreadInput(me, tid, True):
                attached.append(tid)
        try:
            u.BringWindowToTop(target)
            u.SetForegroundWindow(target)
        finally:
            for tid in attached:
                u.AttachThreadInput(me, tid, False)
        return "AttachThreadInput" if u.GetForegroundWindow() == target else None


def _launch(exe, extra_args, headless=False):
    import subprocess
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = _Win.SW_SHOWMINNOACTIVE
    env = dict(os.environ)
    if headless:
        env["MOZ_HEADLESS"] = "1"
        extra_args = ["--headless"] + extra_args
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    subprocess.Popen([exe] + extra_args, startupinfo=si, creationflags=flags, close_fds=True, env=env,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


GUARD_SECONDS = 60  # guard the whole launch, whatever happens, for at least this long


def cmd_ensure_running(args):
    windowed = "--windowed" in args
    token = read_token()
    state, payload = bridge_ping(token)
    if state == "ok":
        out({"ok": True, "started": False, "headless": payload.get("headless"),
             "plugin": payload.get("version"), "zotero": payload.get("zotero")}, 0)
    if state == "no-addon":
        out({"ok": False, "started": False, "error": NO_ADDON_MSG}, 3)
    if os.name != "nt":
        out({"ok": False, "error": "ensure-running is Windows-only; " + NOT_RUNNING_MSG}, 2)
    exe = _zotero_exe()
    if not exe:
        out({"ok": False, "error": "zotero.exe not found; set ZOTERO_EXE"}, 2)

    # Default: headless (--headless + MOZ_HEADLESS=1). Tested on Zotero 10.0.8 in a scratch profile:
    # no window is ever created, and the connector server and the add-on work. While a headless
    # Zotero runs, the user cannot open the Zotero window (a double-click goes to the headless
    # instance); `zbridge.py stop` quits it. `--windowed` gives a normal start with
    # SW_SHOWMINNOACTIVE instead. -silent is not used: the server did not come up with it.
    # In both modes FocusGuard minimizes every Zotero window and gives the focus back, every 100 ms.
    guard = FocusGuard(step=0.1)
    extra = []
    if os.environ.get("ZOTERO_PROFILE_DIR"):  # tests: a separate, scratch profile
        extra = ["-no-remote", "-profile", os.environ["ZOTERO_PROFILE_DIR"]]
    _launch(exe, extra, headless=not windowed)
    up = guard.run(GUARD_SECONDS, stop_when=zotero_listening)
    remaining = GUARD_SECONDS - (time.time() - guard.t0)
    guard.run(max(remaining, 20 if up else 5))

    state, payload = bridge_ping(read_token())
    report = guard.report()
    report["started"] = True
    report["mode"] = "windowed" if windowed else "headless"
    if state == "ok":
        report.update(ok=True, headless=payload.get("headless"), plugin=payload.get("version"),
                      zotero=payload.get("zotero"))
        out(report, 0)
    if state == "no-addon":
        report.update(ok=False, error=NO_ADDON_MSG)
        out(report, 3)
    report.update(ok=False, error="Zotero did not answer on port %d" % PORT)
    out(report, 2)


def cmd_stop():
    """Quit Zotero, but only a headless instance (the add-on refuses to close a visible Zotero)."""
    token = read_token()
    state, payload = bridge_ping(token)
    if state == "not-running":
        out({"ok": True, "stopped": False, "note": "Zotero is not running"}, 0)
    if state == "no-addon":
        out({"ok": False, "error": NO_ADDON_MSG}, 3)
    try:
        status, payload = request("POST", "/agent-bridge/quit", body={}, token=token, timeout=10)
    except (ConnectionError, TimeoutError) as e:
        out({"ok": False, "error": str(e)}, 1)
    if status == 404:
        out({"ok": False, "error": "this add-on version has no quit endpoint (needs 0.2.0+)"}, 3)
    if status != 200:
        out({"ok": False, "httpStatus": status, "response": payload}, 1)
    for _ in range(60):
        time.sleep(0.5)
        if not zotero_listening():
            out({"ok": True, "stopped": True}, 0)
    out({"ok": False, "error": "quit requested but port still answers after 30 s"}, 1)


def cmd_guard(args):
    """Guard for N seconds (default 60) without starting anything; prints the log."""
    secs = float(args[0]) if args else 60.0
    if os.name != "nt":
        out({"ok": False, "error": "Windows-only"}, 1)
    g = FocusGuard(step=0.1)
    g.run(secs)
    r = g.report()
    r["ok"] = True
    out(r, 0)


# ---------- fetch: Zotero + open copies (tier 1) + institutional access (tier 2) ----------
#
# Legal sources only. Never shadow libraries.

UNPAYWALL_EMAIL = os.environ.get("ZBRIDGE_UNPAYWALL_EMAIL", "unpaywall_01@example.com")  # generic contact
WEB_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
API_UA = "zbridge/0.3 (Zotero agent bridge; open-access lookup)"
_WEB = urllib.request.build_opener()  # system proxy settings apply to the outside world
BLOCKED_HOSTS = re.compile(r"sci-hub|scihub|libgen|library\.lol|z-library|zlibrary|annas-archive|booksc", re.I)


def local_config():
    """Machine-specific settings live outside the repository: %LOCALAPPDATA%/zbridge/config.json.
    Keys: institution, vpn_adapter_match (regex on adapter description), core_api_key."""
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    path = os.path.join(base, "zbridge", "config.json")
    try:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
    except (OSError, ValueError):
        cfg = {}
    cfg["_path"] = path
    return cfg


def _get_json(url, timeout=20, headers=None):
    h = {"User-Agent": API_UA, "Accept": "application/json"}
    h.update(headers or {})
    for attempt in range(3):
        try:
            with _WEB.open(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 2:  # rate limited (Semantic Scholar without a key)
                time.sleep(3 * (attempt + 1))
                continue
            raise


def _q(s):
    return urllib.parse.quote(s, safe="")


def candidates_unpaywall(doi, meta):
    d = _get_json(f"https://api.unpaywall.org/v2/{_q(doi)}?email={_q(UNPAYWALL_EMAIL)}")
    meta.setdefault("title", d.get("title"))
    out = []
    locs = ([d["best_oa_location"]] if d.get("best_oa_location") else []) + (d.get("oa_locations") or [])
    for loc in locs:
        if loc and loc.get("url_for_pdf"):
            out.append(loc["url_for_pdf"])
    return out, ("not open access per Unpaywall" if not d.get("is_oa") else None)


def candidates_europepmc(doi, meta):
    q = _q(f'DOI:"{doi}"')
    d = _get_json(f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={q}&format=json&resultType=core")
    out = []
    for r in (d.get("resultList") or {}).get("result") or []:
        meta.setdefault("title", r.get("title"))
        pmcid = r.get("pmcid")
        for u in ((r.get("fullTextUrlList") or {}).get("fullTextUrl") or []):
            if u.get("documentStyle") == "pdf" and u.get("availabilityCode") in ("OA", "F", "free"):
                out.append(u.get("url"))
        if pmcid and r.get("isOpenAccess") == "Y":
            out.append(f"https://europepmc.org/articles/{pmcid}?pdf=render")
            out.append(f"https://www.ncbi.nlm.nih.gov/pmc/articles/{pmcid}/pdf/")
    return [u for u in out if u], (None if out else "no PMC full text")


def candidates_semanticscholar(doi, meta):
    key = os.environ.get("S2_API_KEY") or local_config().get("semantic_scholar_api_key")
    d = _get_json(f"https://api.semanticscholar.org/graph/v1/paper/DOI:{_q(doi)}?fields=title,openAccessPdf,externalIds",
                  headers={"x-api-key": key} if key else None)
    meta.setdefault("title", d.get("title"))
    meta.setdefault("arxiv", (d.get("externalIds") or {}).get("ArXiv"))
    u = (d.get("openAccessPdf") or {}).get("url")
    return ([u] if u else []), (None if u else "no openAccessPdf")


def candidates_openalex(doi, meta):
    d = _get_json(f"https://api.openalex.org/works/https://doi.org/{_q(doi)}")
    meta.setdefault("title", d.get("title"))
    out = []
    best = d.get("best_oa_location") or {}
    if best.get("pdf_url"):
        out.append(best["pdf_url"])
    for loc in d.get("locations") or []:
        if loc.get("pdf_url"):
            out.append(loc["pdf_url"])
    return out, (None if out else "no OA location with a PDF")


def candidates_core(doi, meta):
    key = os.environ.get("CORE_API_KEY") or local_config().get("core_api_key")
    if not key:
        return [], "skipped: no CORE API key (set CORE_API_KEY or core_api_key in the local config)"
    q = _q(f'doi:"{doi}"')
    d = _get_json(f"https://api.core.ac.uk/v3/search/works?q={q}&limit=5",
                  headers={"Authorization": "Bearer " + key})
    out = [r.get("downloadUrl") for r in d.get("results") or [] if r.get("downloadUrl")]
    return out, (None if out else "no CORE full text")


def candidates_preprints(doi, meta):
    out, notes = [], []
    if doi.lower().startswith("10.1101/"):
        for server in ("biorxiv", "medrxiv"):
            try:
                d = _get_json(f"https://api.biorxiv.org/details/{server}/{doi}")
                for c in d.get("collection") or []:
                    v = c.get("version", "1")
                    out.append(f"https://www.{server}.org/content/{doi}v{v}.full.pdf")
            except Exception as e:
                notes.append(f"{server}: {e}")
    arx = meta.get("arxiv")
    if not arx and meta.get("title"):
        q = _q('ti:"%s"' % re.sub(r'["\n]', " ", meta["title"])[:200])
        try:
            with _WEB.open(urllib.request.Request(
                    f"http://export.arxiv.org/api/query?search_query={q}&max_results=3",
                    headers={"User-Agent": API_UA}), timeout=20) as r:
                feed = r.read().decode("utf-8", "replace")
            for entry in re.findall(r"<entry>(.*?)</entry>", feed, re.S):
                t = re.search(r"<title>(.*?)</title>", entry, re.S)
                i = re.search(r"<id>https?://arxiv\.org/abs/([^<]+)</id>", entry)
                if t and i and _title_score(meta["title"], t.group(1)) >= 0.9:
                    arx = i.group(1)
                    break
        except Exception as e:
            notes.append(f"arXiv: {e}")
    if arx:
        out.append(f"https://arxiv.org/pdf/{arx}")
    return out, ("; ".join(notes) if notes else (None if out else "no preprint found"))


TIER1 = [("unpaywall", candidates_unpaywall), ("europepmc", candidates_europepmc),
         ("semanticscholar", candidates_semanticscholar), ("openalex", candidates_openalex),
         ("core", candidates_core), ("preprints", candidates_preprints)]


def _norm_words(s):
    s = re.sub(r"<[^>]+>", " ", s or "").lower()
    return [w for w in re.findall(r"[a-z0-9]+", s) if len(w) > 3]


def _title_score(title, text):
    words = _norm_words(title)
    if not words:
        return 0.0
    hay = set(_norm_words(text))
    return sum(1 for w in words if w in hay) / len(words)


def _pdf_text(data, limit=40):
    """Rough text from the first `limit` Flate streams (stdlib only). Enough to find a title or DOI."""
    import zlib
    chunks = []
    for m in re.finditer(rb"stream\r?\n", data):
        if len(chunks) >= limit:
            break
        start = m.end()
        end = data.find(b"endstream", start)
        if end < 0:
            break
        try:
            raw = zlib.decompress(data[start:end].rstrip(b"\r\n"))
        except zlib.error:
            continue
        parts = re.findall(rb"\(((?:[^()\\]|\\.)*)\)", raw)
        if parts:
            chunks.append(b" ".join(parts).decode("latin-1", "replace"))
        if b"<rdf:" in raw or b"<dc:" in raw:
            chunks.append(raw.decode("utf-8", "replace"))
    info = re.findall(rb"/Title\s*\(((?:[^()\\]|\\.)*)\)", data[:200000])
    chunks.extend(x.decode("latin-1", "replace") for x in info)
    return " ".join(chunks)


def verify_pdf(data, doi, title):
    if not data.startswith(b"%PDF-"):
        return False, "not a PDF"
    if len(data) < 20000:
        return False, f"PDF too small ({len(data)} bytes)"
    text = _pdf_text(data)
    compact = re.sub(r"\s+", "", text).lower()
    if doi.lower() in compact:
        return True, "DOI found in PDF"
    if title:
        score = _title_score(title, text)
        if score >= 0.6:
            return True, f"title words matched ({score:.0%})"
        if len(text) > 2000:
            return False, f"title mismatch ({score:.0%} of title words found)"
    return False, "no extractable text to confirm title/DOI"


def download_pdf(url, doi, title, dest_dir):
    if BLOCKED_HOSTS.search(url):
        return None, "blocked source"
    req = urllib.request.Request(url, headers={"User-Agent": WEB_UA, "Accept": "application/pdf,*/*;q=0.8"})
    with _WEB.open(req, timeout=60) as r:
        data = r.read(80 * 1024 * 1024)
        final = r.geturl()
    if BLOCKED_HOSTS.search(final):
        return None, "redirected to a blocked source"
    ok, why = verify_pdf(data, doi, title)
    if not ok:
        return None, why
    os.makedirs(dest_dir, exist_ok=True)
    path = os.path.join(dest_dir, re.sub(r"[^A-Za-z0-9._-]+", "_", doi) + ".pdf")
    with open(path, "wb") as f:
        f.write(data)
    return path, why


def tdm_candidates(doi, cfg):
    """Publisher text-and-data-mining links registered at Crossref, with the publisher's own token
    from the local config. Access is decided by the publisher (IP entitlement + token)."""
    d = _get_json(f"https://api.crossref.org/works/{_q(doi)}")["message"]
    out = []
    for link in d.get("link") or []:
        u = link.get("URL") or ""
        headers = {}
        if "api.wiley.com/onlinelibrary/tdm" in u:
            if not cfg.get("wiley_tdm_token"):
                out.append((u, None, "needs wiley_tdm_token in the local config"))
                continue
            headers["Wiley-TDM-Client-Token"] = cfg["wiley_tdm_token"]
        elif "api.elsevier.com" in u:
            if not cfg.get("elsevier_api_key"):
                out.append((u, None, "needs elsevier_api_key in the local config"))
                continue
            headers["X-ELS-APIKey"] = cfg["elsevier_api_key"]
            headers["Accept"] = "application/pdf"
        elif link.get("content-type") not in ("application/pdf", "unspecified"):
            continue
        out.append((u, headers, None))
    return list({c[0]: c for c in out}.values())


TDM_STATUS = {400: "token missing", 403: "token invalid or not registered",
              404: "no entitlement from this network (or unknown DOI)", 429: "rate limited"}


def download_pdf_with_headers(url, headers, doi, title, dest_dir):
    h = {"User-Agent": API_UA, "Accept": "application/pdf"}
    h.update(headers or {})
    try:
        with _WEB.open(urllib.request.Request(url, headers=h), timeout=90) as r:
            data = r.read(80 * 1024 * 1024)
    except urllib.error.HTTPError as e:
        meaning = TDM_STATUS.get(e.code) if headers else None
        return None, f"HTTP {e.code}" + (f" ({meaning})" if meaning else "")
    ok, why = verify_pdf(data, doi, title)
    if not ok:
        return None, why
    os.makedirs(dest_dir, exist_ok=True)
    path = os.path.join(dest_dir, re.sub(r"[^A-Za-z0-9._-]+", "_", doi) + ".pdf")
    with open(path, "wb") as f:
        f.write(data)
    return path, why


def vpn_status(cfg):
    """Tier 2 route on this machine: an institutional VPN adapter that is up. Read-only check."""
    pattern = cfg.get("vpn_adapter_match")
    if not pattern or os.name != "nt":
        return {"configured": False}
    import subprocess
    try:
        cp = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                             "Get-NetAdapter -IncludeHidden | Select-Object InterfaceDescription,Status | ConvertTo-Json"],
                            capture_output=True, text=True, timeout=30,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        rows = json.loads(cp.stdout or "[]")
        rows = rows if isinstance(rows, list) else [rows]
    except Exception as e:
        return {"configured": True, "up": False, "error": str(e)}
    hits = [r for r in rows if re.search(pattern, r.get("InterfaceDescription") or "", re.I)]
    return {"configured": True, "up": any(r.get("Status") == "Up" for r in hits),
            "adapters": [f'{r.get("InterfaceDescription")}: {r.get("Status")}' for r in hits]}


def _forticlient_exe():
    """FortiClient's GUI, found via %ProgramFiles% or the uninstall registry (no hard-coded paths)."""
    cands = []
    for var in ("ProgramFiles", "ProgramFiles(x86)"):
        base = os.environ.get(var)
        if base:
            cands.append(os.path.join(base, "Fortinet", "FortiClient", "FortiClient.exe"))
    if os.name == "nt":
        import winreg
        for sub in (r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
                    r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"):
            try:
                root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, sub)
            except OSError:
                continue
            for i in range(winreg.QueryInfoKey(root)[0]):
                try:
                    k = winreg.OpenKey(root, winreg.EnumKey(root, i))
                    name = winreg.QueryValueEx(k, "DisplayName")[0]
                    if "forticlient" in str(name).lower():
                        loc = winreg.QueryValueEx(k, "InstallLocation")[0]
                        if loc:
                            cands.append(os.path.join(loc, "FortiClient.exe"))
                except OSError:
                    continue
    for c in cands:
        if os.path.isfile(c):
            return c
    return None


def ensure_vpn(cfg, wait_seconds=300):
    """If the institutional VPN is down, bring the VPN client window to the front (the one window the
    user wants shown for this) and wait for the user to connect. Never touches credentials."""
    vs = vpn_status(cfg)
    if not vs.get("configured") or vs.get("up"):
        return dict(vs, waited=0, opened=False)
    exe = cfg.get("vpn_client_exe") or _forticlient_exe()
    if not exe or not os.path.isfile(exe):
        return dict(vs, waited=0, opened=False, error="VPN client not found; set vpn_client_exe in the local config")
    import subprocess
    # Starting FortiClient.exe while it runs in the tray shows its window. It is the one window the
    # user wants in front here, because they type their credentials themselves.
    subprocess.Popen([exe], close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)
    print(f"FortiClient opened: please connect the VPN; waiting up to {wait_seconds // 60} min",
          file=sys.stderr, flush=True)
    t0 = time.time()
    while time.time() - t0 < wait_seconds:
        time.sleep(3)
        vs = vpn_status(cfg)
        if vs.get("up"):
            time.sleep(5)  # let routes settle
            return dict(vs, waited=round(time.time() - t0), opened=True)
    return dict(vs, waited=round(time.time() - t0), opened=True, error="VPN not connected; paywalled PDF skipped")


def cmd_ensure_vpn(args):
    secs = int(args[0]) if args and args[0].isdigit() else 300
    r = ensure_vpn(local_config(), secs)
    out(dict(r, ok=bool(r.get("up"))), 0 if r.get("up") else 6)


def _bridge_call(path, body, timeout=300):
    token = read_token()
    status, payload = request("POST", path, body=body, token=token, timeout=timeout)
    if not isinstance(payload, dict):
        payload = {"ok": False, "response": payload}
    payload["httpStatus"] = status
    return payload


def cmd_fetch(args):
    if not args:
        out({"ok": False, "error": "usage: fetch <doi> [--collection NAME]"}, 1)
    raw = args[0]
    coll = args[args.index("--collection") + 1] if "--collection" in args[:-1] else None
    m = re.search(r"10\.\d{4,9}/\S+", raw)
    if not m:
        out({"ok": False, "error": "not a DOI", "input": raw}, 1)
    doi = m.group(0).rstrip(".")
    cfg = local_config()
    report = {"doi": doi, "tiers": {}}

    token = read_token()
    state, _ = bridge_ping(token)
    if state != "ok":
        out({"ok": False, "error": NOT_RUNNING_MSG if state == "not-running" else NO_ADDON_MSG}, 2 if state == "not-running" else 3)
    guard = FocusGuard().start()

    def finish(code):
        # Another add-on (e.g. one that moves attachments to a synced folder) may move the PDF right
        # after import: report the attachment's final location, read back from Zotero.
        p = report.get("pdfPath")
        if report.get("pdfAttached") and report.get("key") and not (p and os.path.isfile(p)):
            for _ in range(8):
                time.sleep(2)
                try:
                    cur = _bridge_call("/agent-bridge/find-pdf", {"key": report["key"]}, timeout=60)
                except (ConnectionError, TimeoutError):
                    break
                if cur.get("pdfPath") and os.path.isfile(cur["pdfPath"]):
                    report["pdfPath"] = cur["pdfPath"]
                    break
        guard.stop()
        report["focusGuard"] = {k: v for k, v in guard.report().items() if k != "log"}
        out(report, code)

    # Tier 0: Zotero itself (add item by DOI + Find Available PDF)
    body = {"doi": doi}
    if coll:
        body["collection"] = coll
    try:
        item = _bridge_call("/agent-bridge/add-doi", body)
    except (ConnectionError, TimeoutError) as e:
        report.update(ok=False, error=f"add-doi failed: {e}")
        finish(1)
    if not item.get("ok"):
        report.update(ok=False, error="add-doi failed", response=item)
        finish(1)
    key = item["key"]
    report.update(key=key, title=item.get("title"), year=item.get("year"), existing=item.get("existing"))
    if not item.get("pdfAttached") and item.get("existing"):
        item = _bridge_call("/agent-bridge/find-pdf", {"key": key})
    report["tiers"]["zotero"] = {"pdf": bool(item.get("pdfAttached")),
                                 "detail": (item.get("pdfLookup") or {}).get("reason") or ("already had a PDF" if item.get("pdfAttached") else None)}
    if item.get("pdfAttached"):
        report.update(ok=True, pdfAttached=True, pdfPath=item.get("pdfPath"), source="zotero")
        finish(0)

    # Tier 1: open copies
    meta = {"title": item.get("title")}
    dest = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "zbridge", "downloads")
    tier1 = report["tiers"]["open_copies"] = {}
    found = None
    for name, fn in TIER1:
        entry = tier1[name] = {}
        try:
            urls, note = fn(doi, meta)
        except Exception as e:
            entry["error"] = f"{type(e).__name__}: {e}"[:200]
            continue
        urls = list(dict.fromkeys(u for u in urls if u))
        entry["candidates"] = len(urls)
        if note:
            entry["note"] = note
        for u in urls:
            try:
                path, why = download_pdf(u, doi, meta.get("title"), dest)
            except Exception as e:
                entry.setdefault("rejected", []).append({"url": u[:150], "why": f"{type(e).__name__}: {e}"[:150]})
                continue
            if path:
                entry["pdf"] = u
                entry["check"] = why
                found = (path, u)
                break
            entry.setdefault("rejected", []).append({"url": u[:150], "why": why})
        if found:
            break

    # Tier 2: institutional access. On this machine it is IP-based (institutional VPN); a login
    # page or bot check is reported, never opened in a window.
    if not found:
        vs = vpn_status(cfg) if "--no-vpn-prompt" in args else ensure_vpn(cfg)
        t2 = report["tiers"]["institutional"] = {"institution": cfg.get("institution"), "vpn": vs}
        if not vs.get("configured"):
            t2["route"] = "not configured (no vpn_adapter_match in %s)" % cfg["_path"]
        elif not vs.get("up"):
            t2["route"] = "unavailable: the institutional VPN is not connected"
        if vs.get("up"):
            # (a) Zotero's Find Available PDF again, now with the institution's IP
            again = _bridge_call("/agent-bridge/find-pdf", {"key": key})
            t2["zotero_find_pdf"] = "PDF found" if again.get("pdfAttached") else (again.get("pdfLookup") or {}).get("reason")
            if again.get("pdfAttached"):
                report.update(ok=True, pdfAttached=True, pdfPath=again.get("pdfPath"), source="institutional (Zotero)")
                finish(0)
            # (b) the article page in Zotero's invisible browser (add-on 0.3.0+)
            try:
                pg = _bridge_call("/agent-bridge/save-from-page", {"key": key}, timeout=240)
            except (ConnectionError, TimeoutError) as e:
                pg = {"ok": False, "error": str(e)}
            if pg.get("httpStatus") == 404:
                t2["publisher_page"] = "skipped: add-on lacks save-from-page (needs 0.3.0)"
            else:
                t2["publisher_page"] = pg.get("pageLookup") or pg.get("error")
                if pg.get("pdfAttached"):
                    report.update(ok=True, pdfAttached=True, pdfPath=pg.get("pdfPath"), source="institutional (publisher page)")
                    finish(0)
        # (c) publisher TDM APIs registered at Crossref (token + IP entitlement)
        tdm = t2["publisher_tdm"] = []
        try:
            cands = tdm_candidates(doi, cfg)
        except Exception as e:
            cands = []
            tdm.append({"error": f"{type(e).__name__}: {e}"[:200]})
        for u, headers, why_not in cands:
            if headers is None:
                tdm.append({"url": u[:150], "skipped": why_not})
                continue
            try:
                path, why = download_pdf_with_headers(u, headers, doi, meta.get("title"), dest)
            except Exception as e:
                tdm.append({"url": u[:150], "why": f"{type(e).__name__}: {e}"[:150]})
                continue
            tdm.append({"url": u[:150], "why": why})
            if path:
                found = (path, u)
                break

    if not found:
        vpn_err = ((report["tiers"].get("institutional") or {}).get("vpn") or {}).get("error")
        report.update(ok=True, pdfAttached=False, pdfPath=None,
                      note=vpn_err or "no legal automated source gave a PDF; tiers tried are listed")
        finish(6 if vpn_err else 5)

    path, url = found
    try:
        att = _bridge_call("/agent-bridge/attach-file",
                           {"key": key, "path": os.path.abspath(path), "sourceURL": url, "title": "Full Text PDF"})
    except (ConnectionError, TimeoutError) as e:
        att = {"ok": False, "error": str(e)}
    if att.get("ok") and att.get("pdfAttached"):
        report.update(ok=True, pdfAttached=True, pdfPath=att.get("pdfPath"), source=url)
        try:
            os.remove(path)
        except OSError:
            pass
        finish(0)
    report.update(ok=True, pdfAttached=False, downloadedPdf=os.path.abspath(path), source=url,
                  note="PDF downloaded but not attached: " + (
                      "add-on lacks attach-file (needs 0.3.0)" if att.get("httpStatus") == 404 else str(att.get("error"))))
    finish(0)


def cmd_attach_file(args):
    """attach-file <itemKey> <pdfPath>: import a local PDF as a stored child attachment (add-on 0.3.0)."""
    if len(args) != 2:
        out({"ok": False, "error": "usage: attach-file <itemKey> <pdfPath>"}, 1)
    try:
        att = _bridge_call("/agent-bridge/attach-file",
                           {"key": args[0], "path": os.path.abspath(args[1])})
    except (ConnectionError, TimeoutError) as e:
        out({"ok": False, "error": str(e)}, 2)
    out(att, 0 if att.get("ok") else 1)


def cmd_import_ris(args):
    """import-ris <file.ris> --collection NAME [--copy-files] (add-on 0.4.0)."""
    usage = "usage: import-ris <file.ris> --collection NAME [--copy-files]"
    if not args:
        out({"ok": False, "error": usage}, 1)
    body = {"path": os.path.abspath(args[0]), "linkFiles": True}
    rest = args[1:]
    i = 0
    while i < len(rest):
        if rest[i] == "--collection" and i + 1 < len(rest):
            body["collection"] = rest[i + 1]
            i += 2
        elif rest[i] == "--copy-files":
            body["linkFiles"] = False
            i += 1
        else:
            out({"ok": False, "error": usage}, 1)
    if "collection" not in body:
        out({"ok": False, "error": usage}, 1)
    _post("/agent-bridge/import-ris", body, timeout=300)


def cmd_merge(args):
    """merge <masterKey> <otherKey> [...] (add-on 0.4.0)."""
    if len(args) < 2:
        out({"ok": False, "error": "usage: merge <masterKey> <otherKey> [<otherKey> ...]"}, 1)
    _post("/agent-bridge/merge", {"masterKey": args[0], "otherKeys": args[1:]}, timeout=120)


def main(argv):
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    cmd, args = argv[0], argv[1:]
    if cmd == "ping":
        cmd_ping()
    elif cmd == "add-doi":
        cmd_add_doi(args)
    elif cmd == "find-pdf":
        cmd_find_pdf(args)
    elif cmd == "ensure-running":
        cmd_ensure_running(args)
    elif cmd == "ensure-vpn":
        cmd_ensure_vpn(args)
    elif cmd == "fetch":
        cmd_fetch(args)
    elif cmd == "attach-file":
        cmd_attach_file(args)
    elif cmd == "import-ris":
        cmd_import_ris(args)
    elif cmd == "merge":
        cmd_merge(args)
    elif cmd == "stop":
        cmd_stop()
    elif cmd == "guard":
        cmd_guard(args)
    else:
        out({"ok": False, "error": f"unknown command: {cmd}"}, 1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
