"""Meta, legend texts and the module list of the toy pipeline (made-up greenhouse controller)."""

PARTS = ["content_top", "content_sense", "content_control", "content_act"]

META = {
    "title": "Toy greenhouse pipeline",
    "subtitle": "From two sensor readings to a daily report: a made-up example for the pipeline-map self-test.",
    "generated": "2026-01-05",
    "repo": "toy_repo",
    "status": [
        "Approved: the sensor step reads both probes every 30 seconds.",
        "In progress: the alarm text is not final.",
        "Open issue: the valve controller has no anti-windup.",
    ],
    "badges": {
        "approved": "Works as described and was run end to end.",
        "candidate": "One of several options; no pick has been made.",
        "in_progress": "Being built or changed now.",
        "open_issue": "A known problem is recorded for this step.",
        "none": "No status to report.",
    },
    "checks": {
        "claude": "An agent judges this step by reading its output.",
        "script": "A script runs alone and says pass or fail.",
        "mixed": "A script runs first, then an agent judges what it cannot.",
        "none": "Nobody checks this step.",
    },
    "roots": {"reports": "reports"},
    "candidates": {"list": [
        {"name": "Fan step 3", "status": "candidate", "node": "act_fans", "folder": "greenhouse", "what": "Fan runs at step 3 of 4; step 4 untested."},
    ]},
    "sources": ["README.md", "docs/notes.md"],
    "forbidden_paths": ["config/*.local.yaml"],
    "no_line_paths": ["docs/run_log.txt"],
}
