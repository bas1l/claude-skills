"""Toy daily report (made-up example)."""
REPORT_HOUR = 6
KEEP_DAYS = 14


def build_report(rows):
    """Average the day's rows into one summary line per sensor."""
    return {k: sum(v) / len(v) for k, v in rows.items()}


def write_report(summary, path):
    """Write the summary as one CSV file."""
    with open(path, "w") as f:
        for k, v in summary.items():
            f.write(f"{k},{v}\n")
