# Lessons from the first real build (a 146-node map, 35 levels)

- **See-also chips to a parent**: opening the target's own level hides where it came from. The chip must open the level that CONTAINS the target and highlight its box (the box stays clickable to drill in). A first version failed 34 of 76 chips on this.
- **Arrow label collisions** appear when 3 or more edges share a gap: labels sit on the same segment, or on a shared stem. The layout engine places labels on the first free spot and widens the gap on failure; if a level still fails, shorten the labels or move a cell.
- **Headless theme**: headless Brave follows the OS theme, so "light" and "dark" runs need `Emulation.setEmulatedMedia` plus an explicit `data-theme`; a check that does not force the theme tests the same theme twice.
- **Inline `<b>` or `<i>` inside SVG text** breaks out of the SVG when the page is parsed as HTML (every following box disappears). build_page.py rewrites them to `<tspan>`; do not paste raw HTML into box text.
- **A script cannot rely on `location.hash` updating synchronously**; the page's `go()` sets the hash and renders the target directly, and the `hashchange` handler renders only when the URL differs from what is shown. Probes call `window.__pm.go(id)`, not the hash.
- **Node count**: aim 60-150; fewer means leaves are too coarse, more means the map is a file listing. Only a warning.
- **Purpose is 2-3 sentences.** The sentence counter ignores abbreviations such as "e.g." and "i.e.", decimals and file names.
- **Forbidden paths** include machine-specific config (`*.local.*`), virtual environments, run outputs and anything the project's rules name. Mention such a file only by citing its tracked example. Refused by name, never opened, also when it does not exist.
- **Logs and handoffs with newest entries on top** drift: cite them without line numbers (`meta.no_line_paths`); the validator rejects line numbers on them.
- **Numbers on a cited line**: the validator checks each digit token of a number's value against the cited lines. Type only what the cited line shows; mark computed values `derived` with a reason. Text-only values ("sv", a list of names) are not numbers: put them in the purpose or the issues.
- **A decision is a UML decision**: two or more guarded exits. A step that merely "checks something" is an action; v1 maps used `decision` for parents and single-exit checks, which migrate_v1.py demotes on request.
- **Delete `__pycache__`** (run with `PYTHONDONTWRITEBYTECODE=1`); one stayed behind in the project and had to be removed by hand.
- **Never open the page or images yourself**; hand over the absolute path. Screenshots from the hidden render check are read only by the checking and cold-read agents.
- **Numbers match whole tokens**, not substrings: "1" was accepted on "FAN_PORT = 18" and "8" in "utf-8". The matcher (`pm_common.numbers_missing`) reads whole tokens and ignores digits inside names (libx264, utf-8, 127.0.0.1); migrate_v1 uses the same matcher and prefers the line that shares words with the label.
- **A probe that skips its own failing case proves nothing**: the See-also probe once skipped targets whose level equalled the current level, which is exactly the bug it was written for. Every parent chip (not the root) must open the containing level with the target highlighted.
- **Page ids are not node ids**: the skip link `#view` reset the map to the root because the hash is routed as a node id; the skip link no longer routes and node ids may not equal page element ids.
- **Final nodes need their title drawn** (beside the circle), otherwise the reader sees an anonymous end.
- **Write HTML only with the build script**: a hook opens `.html` files written with Write or Edit. Templates here use `.tmpl`, `.css` and `.js`.
