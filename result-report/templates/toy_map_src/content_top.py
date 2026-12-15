"""Toy pipeline map: root, three steps, one level below each (all made up; sources are toy_loaders.py and toy_config.yaml)."""
from content_base import D, N, set_children

N("pipeline", "Toy readings", "Raw readings in, slope and error out", "action", children=["s_check", "s_fit", "s_sum"])

N("s_check", "Check readings", "Remove the failed readings", "action", badge="approved",
  badgeNote="Every sentinel reading was removed in the last run.")
N("s_fit", "Fit a line", "Least-squares line and residuals", "action")
N("s_sum", "Summarise", "Slope, intercept and error in one table", "action", badge="open_issue",
  badgeNote="No confidence interval is reported.",
  links=[("fit_line", "the slope comes from this step")])

N("chk_load", "Load readings", "Seeded made-up table of x and y", "action", check="script",
  checkNote="A unit test compares the first rows with fixed values.")
N("chk_drop", "Drop dropouts", "Keep readings above the threshold", "action", badge="approved",
  badgeNote="The threshold removed every sentinel in the last run.", check="script",
  checkNote="A unit test feeds a sentinel and expects it removed.")
N("chk_clean", "Clean table", "Readings without dropouts", "object", type="Table")
N("chk_end", "Stop", "", "final")

N("fit_line", "Fit line", "Slope and intercept by least squares", "action", check="mixed",
  checkNote="A script compares with a library fit; an agent reads the residual plot.")
N("fit_resid", "Residuals", "Observed minus fitted, per reading", "action", check="script",
  checkNote="A unit test checks that the residuals sum to about zero.")

N("sum_stats", "Compute error", "Root mean square of the residuals", "action")
N("sum_table", "Outcome table", "Three metrics and their values", "object", type="Table")

D("chk_load",
  "Draws a made-up table of readings from a seeded random generator. Every 17th reading is replaced by the sentinel value that stands for a sensor dropout.",
  outputs=[("Raw table", "memory, columns x and y")],
  scripts=[("toy_loaders.py:9", "load_raw builds the table")],
  numbers=[("Dropout spacing", "17", "toy_loaders.py:13"), ("Sentinel value", "-999", "toy_loaders.py:6")],
  sources=["toy_loaders.py:6", "toy_loaders.py:9-15"])
D("chk_drop",
  "Tests, for every reading, whether it lies above the dropout threshold. Readings at or below the threshold are removed before any fit.",
  inputs=[("Raw table", "memory")], outputs=[("Kept readings", "memory")],
  scripts=[("toy_loaders.py:18", "load_cleaned keeps readings above the threshold")],
  config=[("toy_config.yaml", ["cleaning.min_valid_reading"])],
  numbers=[("Threshold", "-100", "toy_loaders.py:20")],
  sources=["toy_loaders.py:18-23", "toy_config.yaml:3"])
D("chk_clean",
  "The table of readings that passed the check. It is passed in memory to the fit and never written to a file.",
  inputs=[("Kept readings", "memory")], outputs=[("Clean table", "memory, passed to the fit")],
  scripts=[("toy_loaders.py:23", "load_cleaned returns x and y of the kept rows")],
  sources=["toy_loaders.py:23"])
D("fit_line",
  "Fits one straight line to the clean table. The slope is the covariance of x and y divided by the variance of x.",
  inputs=[("Clean table", "memory")], outputs=[("Slope and intercept", "memory")],
  scripts=[("toy_loaders.py:26", "fit_line computes the slope and the intercept")],
  config=[("toy_config.yaml", ["fit.model"])],
  sources=["toy_loaders.py:26-30", "toy_config.yaml:5"])
D("fit_resid",
  "Computes the fitted value of every kept reading and its residual. The residuals are the input of the error summary.",
  inputs=[("Clean table", "memory"), ("Slope and intercept", "memory")], outputs=[("Residuals", "memory")],
  scripts=[("toy_loaders.py:33", "load_fit returns fitted values and residuals")],
  numbers=[("Digits kept", "4", "toy_loaders.py:37")],
  sources=["toy_loaders.py:33-37"])
D("sum_stats",
  "Takes the root mean square of the residuals as the error of the line. It is reported next to the slope and the intercept.",
  inputs=[("Residuals", "memory")], outputs=[("Error", "memory")],
  scripts=[("toy_loaders.py:44", "the error is the root of the mean squared residual")],
  issues=["No confidence interval is computed."],
  sources=["toy_loaders.py:44"])
D("sum_table",
  "The three metrics of the outcome, one row each. This table is the final outcome of the toy report.",
  inputs=[("Slope, intercept, error", "memory")], outputs=[("Outcome table", "memory")],
  scripts=[("toy_loaders.py:40", "load_outcome returns metric and value columns")],
  numbers=[("Digits kept", "4", "toy_loaders.py:45")],
  sources=["toy_loaders.py:40-45"])

set_children("pipeline", ["s_check", "s_fit", "s_sum"],
             "Failed readings are removed, a straight line is fitted to the rest, and the line and its error are written as one table.",
             {"s_check": (0, 0), "s_fit": (1, 0), "s_sum": (2, 0)},
             [("s_check", "s_fit", "clean table"), ("s_fit", "s_sum", "line, residuals")])
set_children("s_check", ["chk_load", "chk_drop", "chk_clean", "chk_end"],
             "The table is loaded, every reading is tested against the threshold, and the kept readings move on.",
             {"chk_load": (0, 0), "chk_drop": (1, 0), "chk_clean": (2, 0), "chk_end": (3, 0)},
             [("chk_load", "chk_drop", "raw table"), ("chk_drop", "chk_clean", "kept rows"), ("chk_clean", "chk_end", "")])
set_children("s_fit", ["fit_line", "fit_resid"],
             "One line is fitted, then each reading's distance from it is computed.",
             {"fit_line": (0, 0), "fit_resid": (1, 0)},
             [("fit_line", "fit_resid", "slope, intercept")])
set_children("s_sum", ["sum_stats", "sum_table"],
             "The residuals become one error value, which is written with the line.",
             {"sum_stats": (0, 0), "sum_table": (1, 0)},
             [("sum_stats", "sum_table", "error")])
