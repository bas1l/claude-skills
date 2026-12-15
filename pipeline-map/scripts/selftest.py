"""Self-test of pipeline-map on the toy pipeline in templates/: positive chain and negative (broken) variants.

    python selftest.py [--render <scratch folder>]

Positive: make_pipeline -> validate_pipeline -> build_page -> check_page on the toy; export_uml_spec checked by
result-report's uml_build. Negative: each broken variant must be refused by the validator or the layout engine with the
expected message: left-pointing non-feedback edge, crossing diagonals, bad line number, forbidden path (refused
unopened), number not on its cited line, roll-up mismatch, overlapping layout (nudge), missing guard, a feedback edge
that points forward, a bar span conflict, absolute machine path, drifting log cited with line numbers; and, from the
review fixes: numbers matched as whole tokens (1 is not in 18, 8 not in utf-8), reverse edge pairs, a grid key or edge end
that is not a node, reserved page ids, case-insensitive forbidden paths, non-ASCII sentence starts, a fork with four
branches, feedback gutters against forward elbows, collinear edges, final titles, labels by their arrowhead, number
resolution in migrate_v1. With --render the live-DOM check (hidden Brave) runs on the toy page, and on two deliberately
broken pages (a See-also chip that opens the target's own level; a skip link that resets the level), which must fail.
Exit 0 only when everything behaved as expected.
"""
import argparse
import copy
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
TOY_SRC, TOY_REPO = SKILL / "templates" / "toy_src", SKILL / "templates" / "toy_repo"
sys.path.insert(0, str(HERE))

import layout_uml  # noqa: E402
import migrate_v1  # noqa: E402
import validate_pipeline as V  # noqa: E402
from pm_common import DEFAULT_FORBIDDEN, add_result_report_path, is_forbidden, numbers_missing, sentences  # noqa: E402

add_result_report_path()
import uml_build as U  # noqa: E402
from rr_lang import labels  # noqa: E402


def run(*args):
    r = subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, env={**__import__("os").environ, "PYTHONDONTWRITEBYTECODE": "1"})
    return r.returncode, (r.stdout + r.stderr)


def errors_of(data, repo=TOY_REPO):
    return V.validate(data, repo).errs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--render", type=Path, metavar="SCRATCH", help="also run check_page.py --render with this scratch folder")
    a = ap.parse_args()
    failures = []

    def expect(name, cond, detail=""):
        print(("ok   " if cond else "FAIL ") + name + (f"  [{detail}]" if detail and not cond else ""))
        if not cond:
            failures.append(name)

    with tempfile.TemporaryDirectory(prefix="pm_selftest_") as tmp:
        tmp = Path(tmp)
        src = tmp / "src"
        src.mkdir()
        for f in TOY_SRC.glob("*.py"):
            (src / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
        rc, out = run(HERE / "make_pipeline.py", src)
        expect("make_pipeline on the toy", rc == 0, out)
        pj = src / "pipeline.json"
        base = json.loads(pj.read_text(encoding="utf-8"))
        rc, out = run(HERE / "validate_pipeline.py", pj, "--repo", TOY_REPO)
        expect("validator passes the toy", rc == 0 and "RESULT PASS" in out, out)
        page = tmp / "page.htm"
        rc, out = run(HERE / "build_page.py", pj, "--out", page)
        expect("build_page on the toy", rc == 0, out)
        rc, out = run(HERE / "check_page.py", page, pj, "--out", tmp / "check.json", "--text-out", tmp / "dump.txt")
        expect("check_page static on the toy", rc == 0 and "RESULT PASS" in out, out)
        spec = tmp / "control_spec.json"
        rc, out = run(HERE / "export_uml_spec.py", pj, "--level", "control", "--out", spec)
        expect("export_uml_spec writes a spec", rc == 0, out)
        rc, out = run(SKILL.parent / "result-report" / "scripts" / "uml_build.py", spec, "--check-only")
        expect("result-report uml_build accepts the exported spec", rc == 0 and "geometry checks passed" in out, out)
        # embed variant (result-report's iframe): trimmed header, host messaging, dashed ring on the highlighted step and its parents
        import build_page as bp_mod
        epage, _ = bp_mod.build(base, embed={"id": "t1", "highlight": ["sense_temp"]})
        expect("embed build: data-embed, embed config, host messaging, ring",
               ' data-embed>' in epage and 'id="pipeline-embed"' in epage and "__pmOnRender" in epage and epage.count('class="newring"') >= 2)
        plain_page, _ = bp_mod.build(base)
        expect("plain build is unchanged by the embed option", ' data-embed>' not in plain_page and 'id="pipeline-embed"' not in plain_page and 'class="newring"' not in plain_page)
        try:
            bp_mod.build(base, embed={"id": "t1", "highlight": ["no_such_node"]})
            expect("negative: highlight of an unknown node is refused", False)
        except ValueError as e:
            expect("negative: highlight of an unknown node is refused", "highlight" in str(e), str(e))
        if a.render:
            rc, out = run(HERE / "check_page.py", page, pj, "--out", tmp / "check.json", "--render", a.render)
            expect("check_page --render on the toy (hidden Brave)", rc == 0 and "RESULT PASS" in out, out)
            # two deliberately broken pages: the render check must fail on each (hidden Brave again)
            import build_page
            real_templates = build_page.TEMPLATES
            for name, old, new, needle in [
                ("See-also chip that opens the target's own level", "var lvl = PARENT[id] || ROOT;", "var lvl = id;", "chip"),
                ("skip link that routes (resets the level)", "ev.preventDefault();\n      var v = $('view');",
                 "var v = $('view');", "skip link"),
            ]:
                broken = tmp / ("tmpl_" + needle.replace(" ", "_"))
                shutil.copytree(real_templates, broken)
                js = (broken / "page.js").read_text(encoding="utf-8")
                if old not in js:
                    expect("negative render: " + name, False, "mutation anchor not found in page.js")
                    continue
                (broken / "page.js").write_text(js.replace(old, new, 1), encoding="utf-8")
                build_page.TEMPLATES = broken
                try:
                    bpage, _ = build_page.build(base)
                finally:
                    build_page.TEMPLATES = real_templates
                bp = tmp / ("broken_" + needle.replace(" ", "_") + ".htm")
                bp.write_text(bpage, encoding="utf-8")
                rc, out = run(HERE / "check_page.py", bp, pj, "--out", tmp / "check_broken.json", "--render", a.render, "--shots", "none", "--templates", broken)
                expect("negative render: " + name + " is refused by check_page --render", rc == 1 and needle in out, out[-300:])

        # ---------------- negative: validator
        def neg(name, mutate, needle, repo=TOY_REPO):
            d = copy.deepcopy(base)
            mutate(d)
            errs = errors_of(d, repo)
            hit = [e for e in errs if needle in e]
            expect(f"negative: {name}", bool(hit), f"wanted {needle!r}, got {errs[:3]}")
            return errs

        def left_edge(d):
            for e in d["nodes"]["control"]["edges"]:
                if e["feedback"]:
                    e["feedback"] = False
        neg("left-pointing non-feedback edge", left_edge, "points left")

        def crossing(d):
            g = d["nodes"]["control"]["grid"]
            g["control_cmd"], g["control_end"] = {"col": 3, "row": 0}, {"col": 3, "row": 1}
        neg("crossing diagonals", crossing, "cross in the gap")

        def bad_line(d):
            d["nodes"]["sense_temp"]["details"]["scripts"][0]["path"] = "greenhouse/sensors.py:999"
        neg("bad line number", bad_line, "outside greenhouse/sensors.py")

        def forbidden(d):
            d["nodes"]["sense_temp"]["details"]["sources"].append("config/secret.local.yaml")
        errs = neg("forbidden path (refused, not opened)", forbidden, "forbidden source path")
        expect("negative: forbidden path is not reported as missing (it was never opened)", not any("secret.local.yaml" in e and "does not exist" in e for e in errs))

        def wrong_number(d):
            d["nodes"]["sense_temp"]["details"]["numbers"][0]["src"] = "greenhouse/sensors.py:2"
        neg("number not on its cited line", wrong_number, "is not on the cited lines")

        def no_src_number(d):
            d["nodes"]["sense_temp"]["details"]["numbers"][0]["src"] = ""
        neg("number without a source", no_src_number, "no src")

        def rollup(d):
            d["nodes"]["control"]["check"] = "none"
        neg("roll-up mismatch", rollup, "roll-up of its children gives")

        def noguard(d):
            for e in d["nodes"]["control"]["edges"]:
                if e["from"] == "control_safe":
                    e["guard"] = ""
        neg("decision exit without a guard", noguard, "needs a guard")

        def fwd_feedback(d):
            for e in d["nodes"]["report"]["edges"]:
                e["feedback"] = True
        neg("feedback edge that points forward", fwd_feedback, "points forward")

        def bar_conflict(d):
            d["nodes"]["sense"]["grid"]["sense_start"] = {"col": 1, "row": 1}
        neg("bar span conflict (box inside the span of a bar)", bar_conflict, "spans rows")

        def same_cell(d):
            d["nodes"]["act"]["grid"]["act_log"] = {"col": 0, "row": 0}
        neg("two boxes in one cell", same_cell, "share cell")

        def abspath(d):
            d["nodes"]["sense_temp"]["details"]["inputs"][0]["location"] = "C:\\Users\\someone\\probe.txt"
        neg("absolute machine path", abspath, "absolute machine path")

        def drift(d):
            d["nodes"]["act_fans"]["details"]["sources"].append("docs/run_log.txt:1")
        neg("drifting log cited with a line number", drift, "drifts")

        def too_long_label(d):
            d["nodes"]["pipeline"]["edges"][0]["label"] = "x" * 31
        neg("edge label over 30 characters", too_long_label, "label over 30")

        def purpose(d):
            d["nodes"]["sense_temp"]["details"]["purpose"] = "Only one sentence."
        neg("purpose with one sentence", purpose, "purpose must be 2-3 sentences")

        # forbidden path also with a real file present: it must still be refused
        tmp_repo = tmp / "repo"
        (tmp_repo / "config").mkdir(parents=True)
        for f in TOY_REPO.rglob("*"):
            if f.is_file():
                t = tmp_repo / f.relative_to(TOY_REPO)
                t.parent.mkdir(parents=True, exist_ok=True)
                t.write_bytes(f.read_bytes())
        (tmp_repo / "config" / "secret.local.yaml").write_text("key: made-up\n", encoding="utf-8")
        neg("forbidden path although the file exists", forbidden, "forbidden source path", repo=tmp_repo)

        # ---------------- negative: layout engine
        def build_fails(name, mutate, needle, level):
            d = copy.deepcopy(base)
            mutate(d)
            try:
                layout_uml.build_level(level, d["nodes"], "t", labels("en"))
            except ValueError as e:
                expect(f"negative: {name}", needle in str(e), f"wanted {needle!r}, got {str(e)[:200]}")
                return
            expect(f"negative: {name}", False, "the layout was accepted")

        def overlap(d):
            d["nodes"]["control_pid"]["nudge"] = [-330, 0]
        build_fails("overlapping layout (nudge onto a neighbour)", overlap, "overlap", "control")

        def outside(d):
            d["nodes"]["report_build"]["nudge"] = [-400, 0]
        build_fails("box pushed outside the canvas", outside, "outside canvas", "report")


        # ---------------- review fixes: number matcher (whole tokens, not substrings)
        for name, val, text, ok in [
            ("1 is not on a line with 18", "1", "FAN_PORT = 18", False),
            ("8 is not in utf-8", "8", 'open(f, encoding="utf-8")', False),
            ("264 is not in libx264", "264", "codec = libx264", False),
            ("1 is not an octet of 127.0.0.1", "1", "host = 127.0.0.1", False),
            ("1.2 is not the start of 1.2.3", "1.2", "version 1.2.3", False),
            ("8 is not 8 with a minus sign", "8", "t = -8", False),
            ("-8 is not 8 without a sign", "-8", "t = 8", False),
            ("18 is found in 18", "18", "FAN_PORT = 18", True),
            ("8 followed by a unit", "8 GB", "needs 8GB of memory", True),
            ("1.2 followed by a unit letter", "1.2s", "took 1.2s", True),
            ("thousand separator is ignored", "1,000", "n = 1000", True),
            ("-8 with its sign", "-8", "t = -8 C", True),
            ("127.0.0.1 as a whole", "127.0.0.1", "host = 127.0.0.1", True),
            ("utf-8 as a whole value", "utf-8", 'encoding="utf-8"', True),
            ("8 inside a range 1-8", "8", "levels 1-8", True),
            ("600 is the same number as 600.0", "600", "startup_timeout_s: 600.0", True),
            ("1 is not the same number as 1.5", "1", "x = 1.5", False),
            ("a name in the value (p95) must appear in the text", "p95 1.568 s", "latency 1.568 s", False),
            ("a name in the value (p95) found in the text", "median 1.025 s, p95 1.568 s (measured)", "median 1.025 s, p95 1.568 s", True),
        ]:
            expect("number matcher: " + name, (numbers_missing(val, text) == []) == ok, f"{val!r} in {text!r}: {numbers_missing(val, text)}")

        def sub_number(d):
            d["nodes"]["act_fans"]["details"]["numbers"][1]["value"] = "1"  # "FAN_PORT = 18" holds 18, not 1
        neg("number that is only a substring of the cited number", sub_number, "is not on the cited lines")

        # ---------------- review fixes: validator robustness and new rules
        def reverse_pair(d):
            p = d["nodes"]["report"]
            p["grid"]["report_file"] = {"col": 0, "row": 1}
            p["edges"] = [{"from": "report_build", "to": "report_file", "label": "daily summary", "guard": "", "feedback": False},
                          {"from": "report_file", "to": "report_build", "label": "back up", "guard": "", "feedback": False}]
        neg("reverse edge pair among normal edges", reverse_pair, "reverse edge")

        def ghost(d):
            p = d["nodes"]["report"]
            p["grid"]["ghost"] = {"col": 3, "row": 3}
            p["edges"].append({"from": "report_file", "to": "ghost", "label": "x", "guard": "", "feedback": False})
        try:
            errs = neg("grid key and edge end that are not nodes (reported, no crash)", ghost, "ghost")
        except Exception as e:  # noqa: BLE001
            expect("negative: grid key and edge end that are not nodes (reported, no crash)", False, f"{type(e).__name__}: {e}")

        def foreign_end(d):
            d["nodes"]["report"]["edges"].append({"from": "report_file", "to": "sense", "label": "x", "guard": "", "feedback": False})
        neg("edge end that is a node of another level", foreign_end, "must be children of this level")

        d = copy.deepcopy(base)
        d = json.loads(json.dumps(d).replace('"report_file"', '"view"'))
        expect("negative: node id equal to a page element id", any("used by an element of the page" in e for e in errors_of(d)))

        def upper_forbidden(d):
            d["nodes"]["sense_temp"]["details"]["sources"].append("CONFIG/Secret.LOCAL.yaml")
        neg("forbidden path in another letter case", upper_forbidden, "forbidden source path", repo=tmp_repo)
        expect("negative: .VENV folder is forbidden in any case", is_forbidden("tools/.VENV/lib/x.py", DEFAULT_FORBIDDEN))

        def non_ascii_purpose(d):
            d["nodes"]["report_file"]["details"]["purpose"] = "Skriver rapporten. \u00d6ppnas av anv\u00e4ndaren."
        d = copy.deepcopy(base)
        non_ascii_purpose(d)
        expect("non-ASCII capital starts a sentence (2 sentences found)", not any("purpose must be" in e for e in errors_of(d)) and len(sentences("A \u00c5ker. \u00c9n bil. \u00d6ver.")) == 3)

        def four_fork(d):
            n = d["nodes"]
            p = n["sense"]
            for i, k in enumerate(["sense_x1", "sense_x2"]):
                n[k] = copy.deepcopy(n["sense_temp"])
                n[k]["id"], n[k]["title"] = k, f"Extra {i}"
                p["children"].append(k)
                p["grid"][k] = {"col": 2, "row": 2 + i}
                p["edges"] += [{"from": "sense_fork", "to": k, "label": "", "guard": "", "feedback": False},
                               {"from": k, "to": "sense_join", "label": "", "guard": "", "feedback": False}]
            p["grid"]["sense_fork"] = {"col": 1, "row": 1}
            p["grid"]["sense_join"] = {"col": 3, "row": 1}
        d = copy.deepcopy(base)
        four_fork(d)
        errs = [e for e in errors_of(d) if "sense" in e and "purpose" not in e]
        expect("fork with four branches passes the validator (bar edges are exempt from the one-row rule)", not errs, errs[:3])
        try:
            res = layout_uml.build_level("sense", d["nodes"], "t", labels("en"))
            expect("fork with four branches builds a layout that passes uml_build", len(res["spec"]["boxes"]) == 8)
        except ValueError as e:
            expect("fork with four branches builds a layout that passes uml_build", False, str(e)[:200])

        # ---------------- review fixes: layout engine
        def routes_of(res):
            sp = res["spec"]
            geo = U.geometry_of(sp["boxes"], sp["layout"], sp["canvas"])
            return [U.route(e, geo) for e in sp["edges"]]

        d = copy.deepcopy(base)
        d["nodes"]["act"]["edges"].append({"from": "act_log", "to": "act_valves", "label": "retry", "guard": "", "feedback": True})
        expect("feedback gutter next to a forward elbow: validator accepts", not [e for e in errors_of(d) if "level act" in e])
        try:
            res = layout_uml.build_level("act", d["nodes"], "t", labels("en"))
            clash = layout_uml.collinear_problems(res["meta"], routes_of(res))
            expect("feedback gutter does not run on top of a forward elbow", not clash, clash)
        except ValueError as e:
            expect("feedback gutter does not run on top of a forward elbow", False, str(e)[:200])

        expect("collinear check flags two edges on one line", bool(layout_uml.collinear_problems(
            [{"frm": "a", "to": "b"}, {"frm": "c", "to": "d"}], [[(0, 0), (0, 50)], [(0, 10), (0, 60)]])))
        expect("collinear check lets edges that share a source share a stem", not layout_uml.collinear_problems(
            [{"frm": "a", "to": "b"}, {"frm": "a", "to": "d"}], [[(0, 0), (0, 50)], [(0, 0), (0, 60)]]))

        def decision_clash(d):
            n = d["nodes"]
            p = n["control"]
            n["control_x"] = copy.deepcopy(n["control_cmd"])
            n["control_x"]["id"], n["control_x"]["title"] = "control_x", "Other path"
            p["children"].append("control_x")
            p["grid"]["control_x"] = {"col": 1, "row": 2}
            p["edges"] += [{"from": "control_safe", "to": "control_x", "label": "", "guard": "other", "feedback": False},
                           {"from": "control_pid", "to": "control_safe", "label": "again", "guard": "", "feedback": True}]
        build_fails("feedback edge entering a decision from below next to its exit", decision_clash, "run on top of each other", "control")

        cands = layout_uml.label_candidates([(0, 0), (400, 0), (400, 50), (520, 50)], 80)
        expect("label goes on the segment next to the arrowhead when it fits", bool(cands) and abs(cands[0][0] - 474) < 1 and cands[0][1] == 44, cands[:1])

        spec = layout_uml.build_level("control", base["nodes"], "t", labels("en"))
        expect("final node shows its title beside the circle", spec["spec"]["boxes"]["control_end"].get("name") == "Stop" and ">Stop<" in spec["svg"])

        # ---------------- review fixes: migrate_v1.resolve_number
        mrepo = tmp / "mig"
        (mrepo / "docs").mkdir(parents=True)
        (mrepo / "runner.py").write_text("port = 18\nframes = 1\nQueue size = 8 items\n", encoding="utf-8")
        (mrepo / "docs" / "log.txt").write_text("Queue size = 8 items\n", encoding="utf-8")
        node = {"details": {"sources": ["docs/log.txt", "runner.py"], "scripts": [], "config": []}}
        got = migrate_v1.resolve_number(mrepo, list(DEFAULT_FORBIDDEN), node, {"label": "Queue size", "value": "8"}, {}, ["docs/log.txt"])
        expect("migrate: whole token and label words pick the right line, a no-line file is skipped, not fatal", got == "runner.py:3", got)
        node2 = {"details": {"sources": ["runner.py"], "scripts": [], "config": []}}
        got = migrate_v1.resolve_number(mrepo, list(DEFAULT_FORBIDDEN), node2, {"label": "Frames", "value": "1"}, {})
        expect("migrate: a whole-file citation resolves to a line (no early give-up)", got == "runner.py:2", got)
        got = migrate_v1.resolve_number(mrepo, list(DEFAULT_FORBIDDEN), node2, {"label": "Port", "value": "1"}, {})
        expect("migrate: 1 is not found in 18", got == "runner.py:2", got)

        # a title over 30 characters is refused by the validator
        d = copy.deepcopy(base)
        d["nodes"]["report_build"]["title"] = "x" * 31
        expect("negative: title over 30 characters", any("title must be" in e for e in errors_of(d)))

    print("SELFTEST", "PASS" if not failures else f"FAIL ({len(failures)}): {failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"ERROR: {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(2)
