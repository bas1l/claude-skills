"""Root and level 0 of the toy pipeline."""
from content_base import D, N, set_children

N("pipeline", "Toy greenhouse", "Sensors in, valve and fan commands out, daily report", "action",
  children=["sense", "control", "act", "report", "config"])

N("sense", "Read sensors", "Two probes joined into one frame", "action", badge="approved",
  badgeNote="Both probes read every 30 seconds in the last test run.",
  links=[("control_compare", "the frame is compared with the setpoint there")])
N("control", "Control loop", "Compare, check limits, compute valve command", "action", badge="open_issue",
  badgeNote="The valve controller has no anti-windup yet.",
  links=[("config", "setpoints and limits come from the config file")])
N("act", "Drive actuators", "Valve over the bus, fan by steps", "action")
N("report", "Daily report", "Average the day, write one CSV", "action")

N("config", "Config file", "Setpoint, limits, fan steps, report hour", "datastore", file="default.yaml",
  badge="approved", badgeNote="Read once at start.", check="script",
  checkNote="A unit test loads the file and compares the keys.")
D("config",
  "The configuration file holds the temperature setpoint, the hard limit, the number of fan steps and the report hour. "
  "Every other step reads its constants from here or from module constants of the same value.",
  inputs=[("Edited file", "config/default.yaml")],
  outputs=[("Setpoint and limits", "config/default.yaml")],
  config=[("config/default.yaml", ["setpoint_c", "limits.hard_c", "fan.steps"])],
  numbers=[("Setpoint", "24.0 C", "config/default.yaml:2"), ("Hard limit", "38.0 C", "config/default.yaml:4")],
  issues=["The humidity limit is defined but no step uses it."],
  sources=["config/default.yaml:1-10"])

set_children("pipeline", ["sense", "control", "act", "report", "config"],
             "Two probes feed a control loop; the loop drives a valve and a fan, and a daily report summarises the logs.",
             {"sense": (0, 0), "control": (1, 0), "act": (2, 0), "report": (3, 0), "config": (1, 1)},
             [("sense", "control", "sensor frame"), ("control", "act", "valve commands"),
              ("act", "report", "actuator log"), ("config", "control", "setpoints")])
