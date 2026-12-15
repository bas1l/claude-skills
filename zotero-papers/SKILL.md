---
name: zotero-papers
description: Get the full text of a scientific paper (paywalled or not) through the user's local Zotero. Use whenever research needs a paper's PDF or measured values from a paper, or a paper came back "paywalled" / "not accessible". Opens Zotero, adds the paper by DOI through the agent-bridge add-on, then reads the PDF from Zotero storage.
---

# Papers through Zotero

The user allows agents to OPEN Zotero for this, in the background only: Zotero must never show a window over the
user's work or take the focus. `zbridge.py ensure-running` is the only sanctioned way to start it.

Paths below use environment variables; `<skill>` is this skill's folder (`~/.claude/skills/zotero-papers`).

## Routine
1. **Open Zotero in the background.** Run `python -I -X utf8 <skill>/bridge/zbridge.py ensure-running`. If Zotero is
   already running it does nothing. Otherwise it starts Zotero headless (no window at all), guards the launch for
   60 s (minimizes any Zotero window without activating it and gives the focus back) and waits for the add-on. Never
   start Zotero any other way. A Zotero you started headless blocks the user from opening the Zotero window, so when
   your work is done run `zbridge.py stop` (it only quits a headless Zotero). Leave a Zotero the user started alone.
2. **Find the DOI online.** Check title, authors and year. Never use a DOI recalled from memory without checking it.
3. **Add the paper:** `python -I -X utf8 <skill>/bridge/zbridge.py add-doi <doi>`. The item goes into the
   "Agent imports" collection and Zotero runs Find Available PDF; the JSON reply gives the item key and the PDF path.
   Retry a missing PDF with `zbridge.py find-pdf <key>`.
4. **Read the PDF** at the `pdfPath` in the JSON reply. Do not assume `storage\<itemKey>\`: an add-on that moves
   attachments to a synced folder may relocate it; `zbridge.py find-pdf <key>` prints the current path. Cite page
   or table for every value you take from it.
5. **No PDF?** Run `python -I -X utf8 <skill>/bridge/zbridge.py fetch <doi>`: it tries Zotero, then open-access
   sources, then the user's institutional access (if configured). Never hand the user manual or mouse-only steps;
   if every automated tier fails, report which tiers were tried and why each failed.

## Institutional access (FortiClient VPN)
- The user has legal institutional access to paywalled journals. It works through the institution's **FortiClient
  VPN**: while the VPN is connected, publisher sites recognise the network and Zotero's Find Available PDF gets the
  full text. A Zotero account gives no publisher access by itself, and no Zotero proxy is configured.
- Connecting needs the user's id and password, typed by hand in FortiClient. `fetch` (via `zbridge.py ensure-vpn`)
  handles it: it checks the VPN only when a PDF is still missing after Zotero and the open-access sources. If the VPN
  is down, it opens the FortiClient window **in front** (the one window the user wants shown here), prints that it is
  waiting, polls for up to 5 min, then continues the fetch by itself. On timeout it reports "VPN not connected;
  paywalled PDF skipped".
- Never read, store, type or ask for the VPN credentials, and never automate the login fields. Never disconnect the
  VPN afterwards; leave it as the user set it.

## Windows on the user's screen
- Zotero: background only (headless start, focus guard); it must never cover the user's work.
- FortiClient: may be brought to the front, and only when a paywalled PDF needs the VPN and it is down.
- Nothing else: no other windows, no sound.

## If the bridge add-on is missing
`<skill>/bridge/README.md` explains the build and install. Install only while Zotero is closed.

## Rules
- Never write to `zotero.sqlite`. To search the library, copy `zotero.sqlite` (plus `-wal` and `-shm`) to a scratch
  folder and query the copy; run Python with `-I -X utf8`.
- Never delete or modify existing library items.
- Never send the user's personal details to an external service.
- This folder is part of a public repository: no personal data, machine paths or email addresses in any file here.
