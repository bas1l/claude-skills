"""Levels 'act' (a group with a nested level using swimlanes) and 'report'."""
from content_base import D, N, set_children

# ---- act
N("act_valves", "Valve path", "Command over the bus to the field device", "action", badge="approved",
  badgeNote="Acknowledged in 1.4 s in the last log entry.")
N("act_fans", "Fan steps", "Four fixed fan speeds", "action", badge="candidate",
  badgeNote="Step 3 tested; step 4 not yet.", check="claude", checkNote="An agent listens to the fan log of a test run.", checkUnsure=True)
N("act_log", "Actuator log", "One line per valve or fan event", "datastore", file="actuators.csv",
  links=[("report", "the daily report reads this log")])

D("act_fans", "Maps a requested level to one of four fixed fan steps and writes it to the fan port. "
  "A level above four is clamped to four.",
  inputs=[("Fan level", "memory")], outputs=[("Fan step", "bus port 18")],
  scripts=[("greenhouse/actuators.py:23", "set_fan clamps to FAN_STEPS")],
  config=[("config/default.yaml", ["fan.steps"])],
  numbers=[("Fan steps", "4", "greenhouse/actuators.py:4"), ("Fan port", "18", "greenhouse/actuators.py:3")],
  issues=["The fan was never tested above step 3."], sources=["greenhouse/actuators.py:3-4", "docs/run_log.txt"])
D("act_log", "Collects one line for every valve or fan event. "
  "The daily report reads this file.",
  inputs=[("Valve and fan events", "memory")], outputs=[("actuators.csv", "{reports}/actuators.csv")],
  sources=["greenhouse/actuators.py:1-6"])

set_children("act", ["act_valves", "act_fans", "act_log"],
             "The valve path talks to a field device; the fan has four steps; both write events to one log.",
             {"act_valves": (0, 0), "act_fans": (1, 0), "act_log": (1, 1)},
             [("act_valves", "act_fans", "valve state"), ("act_valves", "act_log", "valve events"), ("act_fans", "act_log", "fan events")])

# ---- act_valves (lanes: controller / field device)
N("valve_cmd", "Valve opening", "Percent from the control loop", "object", type="Percent", lane="Controller")
N("valve_send", "Send over bus", "Writes the opening to the valve port", "action", lane="Controller", check="script",
  checkNote="A unit test fakes the bus and compares the written value.")
N("valve_drive", "Move valve motor", "Field device moves the motor", "action", lane="Field device", stereotype="external",
  badge="approved", badgeNote="Motor moved to the target in every logged test.")
N("valve_ack", "Acknowledge", "Final opening reported back", "action", lane="Field device", badge="open_issue",
  badgeNote="Timeout of 2 s is shorter than one slow motor move.")

D("valve_cmd", "Holds the valve opening that the control loop computed. "
  "It stays in memory until the send step reads it.",
  inputs=[("Valve opening", "commands.json")], outputs=[("Opening", "memory")],
  sources=["greenhouse/actuators.py:8-10"])
D("valve_send", "Writes the integer opening to the valve port on the bus. "
  "The write is not confirmed until the field device acknowledges.",
  inputs=[("Opening", "memory")], outputs=[("Bus write", "bus port 17")],
  scripts=[("greenhouse/actuators.py:8", "send_valve writes int(percent)")],
  numbers=[("Valve port", "17", "greenhouse/actuators.py:2")], sources=["greenhouse/actuators.py:2", "greenhouse/actuators.py:8-10"])
D("valve_drive", "The field device receives the opening and moves the valve motor. "
  "This code runs on the device, outside the main program.",
  inputs=[("Bus write", "bus port 17")], outputs=[("Measured opening", "device memory")],
  scripts=[("greenhouse/actuators.py:13", "drive_valve moves the motor")], sources=["greenhouse/actuators.py:13-15"])
D("valve_ack", "The field device reports the final opening back within a timeout. "
  "A late answer is logged as a failure.",
  inputs=[("Measured opening", "device memory")], outputs=[("Acknowledgement", "bus")],
  scripts=[("greenhouse/actuators.py:18", "acknowledge waits for the ack")],
  numbers=[("Ack timeout", "2 s", "greenhouse/actuators.py:5")],
  issues=["The timeout is shorter than one slow motor move (docs/run_log.txt)."],
  sources=["greenhouse/actuators.py:5", "greenhouse/actuators.py:18-20", "docs/run_log.txt"])

set_children("act_valves", ["valve_cmd", "valve_send", "valve_drive", "valve_ack"],
             "The controller lane sends the opening; the field lane moves the motor and answers.",
             {"valve_cmd": (0, 0), "valve_send": (1, 0), "valve_drive": (2, 1), "valve_ack": (3, 1)},
             [("valve_cmd", "valve_send", "opening"), ("valve_send", "valve_drive", "bus write"),
              ("valve_drive", "valve_ack", "measured opening")])

# ---- report
N("report_build", "Build summary", "Average the day's rows per sensor", "action", check="script",
  checkNote="A unit test compares the averages.",
  links=[("act_valves", "valve events are part of the rows it averages")])
N("report_file", "Daily CSV", "One summary file per day", "datastore", file="daily.csv", badge="candidate",
  badgeNote="CSV or JSON is not decided yet.")

D("report_build", "Averages all rows of the day into one value per sensor. "
  "It runs once a day at the configured hour.",
  inputs=[("actuators.csv", "{reports}/actuators.csv")], outputs=[("Summary", "memory")],
  scripts=[("greenhouse/report.py:6", "build_report averages per key")],
  config=[("config/default.yaml", ["report.hour"])],
  numbers=[("Report hour", "6", "greenhouse/report.py:2")], sources=["greenhouse/report.py:2", "greenhouse/report.py:6-8"])
D("report_file", "Stores the summary as one CSV file per day and keeps the last two weeks. "
  "Older files are deleted by hand.",
  inputs=[("Summary", "memory")], outputs=[("daily.csv", "{reports}/daily.csv")],
  scripts=[("greenhouse/report.py:11", "write_report writes key,value lines")],
  numbers=[("Days kept", "14", "greenhouse/report.py:3")], issues=["Deleting old files is manual."],
  sources=["greenhouse/report.py:3", "greenhouse/report.py:11-15"])

set_children("report", ["report_build", "report_file"],
             "The day's log rows are averaged and written as one CSV file.",
             {"report_build": (0, 0), "report_file": (1, 0)},
             [("report_build", "report_file", "daily summary")])
