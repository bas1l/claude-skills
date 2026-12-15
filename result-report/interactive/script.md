# Python explorer script (interactive)

`scripts/explorer.py` reads the same content file as the page and lets the user explore the input data, the data after each stage, and the final outcome with the full loader output (not a sample).

```
python "${CLAUDE_SKILL_DIR}/scripts/explorer.py" content.yaml [--lang en] [--stage ID]   # matplotlib window: the USER runs this
python "${CLAUDE_SKILL_DIR}/scripts/explorer.py" content.yaml --text                      # same summaries in the terminal
python "${CLAUDE_SKILL_DIR}/scripts/explorer.py" content.yaml --check                     # headless self-test (Claude runs this)
```

Window: radio buttons pick the stage; the info panel shows purpose, real/made tag and origin, rows in, and a column summary; the main panel shows the stage's visual with its caption; below it the info panel and a plot of the chosen column (histogram, or scatter against another column). `--check` also renders the visual of every stage and result and prints the visual coverage.

## Rules

- Claude runs only `--check` and `--text`; the window is for the user (no window is opened by Claude).
- Premises are checked on start (`--skip-premises` for drafts only).
- Needs `matplotlib`. Loader and premise errors raise; there is no fallback data.

## When to extend

This is a first version with no earlier source. For a project that needs more (joins between stages, per-unit selection, the diagram), add a project-local script that imports `rr_content.Content` and `rr_content.snapshot` from this skill's `scripts/` rather than forking the loaders.
