"""Level 1 'control': a decision with guarded exits and one feedback edge."""
from content_base import D, N, edge, set_children

N("control_compare", "Compare to setpoint", "Smoothed error between frame and setpoint", "action", check="script",
  checkNote="A unit test checks the smoothing weights.")
N("control_safe", "Within safe limits?", "Stops the normal path above the hard limit", "decision", badge="approved",
  badgeNote="Hard limit tested at 38.0 degrees.", check="mixed",
  checkNote="A script tests the comparison; an agent reads the alarm path in a run.")
N("control_pid", "Valve command", "Controller output as a valve opening", "action", badge="open_issue",
  badgeNote="No anti-windup: the integral term can grow without bound.", check="script",
  checkNote="A unit test covers the clamp to 0-100 percent.")
N("control_alarm", "Raise alarm", "Writes one alarm line for the operator", "action", badge="in_progress",
  badgeNote="The alarm wording is not final.", check="claude", checkNote="An agent reads the alarm text of a hot run.")
N("control_cmd", "commands.json", "Valve opening handed to the actuators", "datastore", file="commands.json")
N("control_end", "Stop", "", "final")
N("control_note", "", "Limits come from the config file", "note", attach="control_safe")

D("control_compare",
  "Computes the error between the temperature in the frame and the setpoint. "
  "It blends in the previous error so single noisy readings do not move the valve.",
  inputs=[("Frame", "memory"), ("Previous error", "memory, from the valve step")], outputs=[("Smoothed error", "memory")],
  scripts=[("greenhouse/controller.py:7", "compare blends 0.7 new and 0.3 previous error")],
  numbers=[("Weight of new error", "0.7", "greenhouse/controller.py:10")],
  sources=["greenhouse/controller.py:7-11"])
D("control_safe",
  "Decides whether the temperature in the frame is below the hard limit. "
  "Above the limit the normal path stops and the alarm path runs instead.",
  inputs=[("Smoothed error", "memory"), ("Frame", "memory")], outputs=[("Yes or no", "memory")],
  scripts=[("greenhouse/controller.py:13", "within_limits compares with HARD_LIMIT_C")],
  config=[("config/default.yaml", ["limits.hard_c"])],
  numbers=[("Hard limit", "38.0 C", "greenhouse/controller.py:4")],
  sources=["greenhouse/controller.py:4", "greenhouse/controller.py:13-15"])
D("control_pid",
  "Turns the error and its running sum into a valve opening between 0 and 100 percent. "
  "The running sum is never reset, which is the open issue.",
  inputs=[("Smoothed error", "memory")], outputs=[("Valve opening", "commands.json")],
  scripts=[("greenhouse/controller.py:18", "valve_command applies KP and KI and clamps")],
  config=[("config/default.yaml", ["setpoint_c"])],
  numbers=[("Proportional gain", "0.8", "greenhouse/controller.py:2"), ("Integral gain", "0.05", "greenhouse/controller.py:3")],
  issues=["No anti-windup."], sources=["greenhouse/controller.py:2-3", "greenhouse/controller.py:18-21"])
D("control_alarm",
  "Builds one alarm line with the temperature and writes it for the operator. "
  "It replaces the valve command while the temperature stays above the limit.",
  inputs=[("Frame", "memory")], outputs=[("Alarm line", "{reports}/alarm.txt")],
  scripts=[("greenhouse/controller.py:24", "raise_alarm formats the line")],
  issues=["The wording was written for the first demo and not reviewed."],
  sources=["greenhouse/controller.py:24-26"], verified=False, missing="No run with a real alarm was found.")
D("control_cmd",
  "Holds the latest valve opening so that the actuator step can read it. "
  "It is overwritten on every sample period.",
  inputs=[("Valve opening", "memory")], outputs=[("commands.json", "{reports}/commands.json")],
  numbers=[("Overwrite period", "30 s", "greenhouse/sensors.py:4")],
  sources=["greenhouse/controller.py:18-21"])

set_children("control", ["control_compare", "control_safe", "control_pid", "control_alarm", "control_cmd", "control_end", "control_note"],
             "The error is compared with the setpoint, a safety decision splits normal control from the alarm, and the valve step feeds its error back.",
             {"control_compare": (0, 1), "control_safe": (1, 1), "control_pid": (2, 1), "control_alarm": (2, 0),
              "control_cmd": (3, 1), "control_end": (3, 0), "control_note": (1, 0)},
             [("control_compare", "control_safe", "smoothed error"),
              edge("control_safe", "control_pid", "", guard="yes"),
              edge("control_safe", "control_alarm", "", guard="too hot"),
              ("control_pid", "control_cmd", "valve opening"),
              ("control_alarm", "control_end", ""),
              edge("control_pid", "control_compare", "previous error", feedback=True)])
