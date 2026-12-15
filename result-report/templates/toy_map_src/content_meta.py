"""Meta and module list of the toy pipeline map of content.example.yaml (MADE UP: three steps of a toy readings pipeline).

Rebuild the generated toy_pipeline.json from this folder (PM = the pipeline-map skill folder, run from templates/):
    python PM/scripts/make_pipeline.py toy_map_src --out toy_pipeline.json
    python PM/scripts/validate_pipeline.py toy_pipeline.json --repo .
"""

PARTS = ["content_top"]

META = {
    "title": "Toy readings pipeline",
    "subtitle": "Check the readings, fit a line, summarise it: a made-up example for result-report.",
    "generated": "2026-11-23",
    "repo": "toy",
    "status": [
        "Approved: the dropout check removes every sentinel reading.",
        "Open issue: the summary reports no confidence interval.",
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
    "sources": ["toy_loaders.py", "toy_config.yaml"],
}
