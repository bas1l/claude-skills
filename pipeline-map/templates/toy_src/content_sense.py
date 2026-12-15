"""Level 1 'sense': a fork reads both probes in parallel, a join merges them into one frame."""
from content_base import D, N, set_children

N("sense_start", "Start", "", "start")
N("sense_fork", "", "", "fork")
N("sense_temp", "Read temperature", "Probe on pin 4, tenths of a degree", "action", badge="approved",
  badgeNote="Read 2880 times in the last test run.", check="script",
  checkNote="A unit test feeds fake bus values and compares the result.")
N("sense_humid", "Read humidity", "Probe on pin 5, half percent steps", "action", check="script",
  checkNote="A unit test feeds fake bus values and compares the result.")
N("sense_join", "", "", "join")
N("sense_frame", "Sensor frame", "One record with both readings", "object", type="Frame", badge="in_progress",
  badgeNote="The frame has no timestamp field yet.", check="mixed",
  checkNote="A script checks the range; an agent reads sample frames for plausibility.")

D("sense_temp",
  "Reads the raw value of the temperature probe over the bus and scales it to degrees Celsius. "
  "It runs once per sample period in parallel with the humidity read.",
  inputs=[("Raw probe value", "bus pin 4")], outputs=[("Temperature", "memory, degrees Celsius")],
  scripts=[("greenhouse/sensors.py:8", "read_temperature scales the raw value by 0.1")],
  numbers=[("Sample period", "30 s", "greenhouse/sensors.py:4"), ("Probe pin", "4", "greenhouse/sensors.py:2")],
  sources=["greenhouse/sensors.py:2-12"])
D("sense_humid",
  "Reads the raw value of the humidity probe and scales it to percent. "
  "It runs in parallel with the temperature read and has no range check of its own.",
  inputs=[("Raw probe value", "bus pin 5")], outputs=[("Humidity", "memory, percent")],
  scripts=[("greenhouse/sensors.py:14", "read_humidity scales the raw value by 0.5")],
  numbers=[("Probe pin", "5", "greenhouse/sensors.py:3")],
  issues=["No range check: a stuck probe passes through unnoticed."],
  sources=["greenhouse/sensors.py:3", "greenhouse/sensors.py:14-17"])
D("sense_frame",
  "Joins both readings into one frame and rejects a temperature outside the allowed range. "
  "The frame is passed in memory to the control loop.",
  inputs=[("Temperature", "memory"), ("Humidity", "memory")], outputs=[("Frame", "memory, passed to the control loop")],
  scripts=[("greenhouse/sensors.py:20", "make_frame joins and range-checks")],
  numbers=[("Upper range limit", "60.0 C", "greenhouse/sensors.py:5")],
  issues=["The first week showed one probe drifting by 0.4 degrees (docs/notes.md)."],
  sources=["greenhouse/sensors.py:20-24", "docs/notes.md"], verified=False,
  missing="No test output for the range check was found in the toy repository.")

set_children("sense", ["sense_start", "sense_fork", "sense_temp", "sense_humid", "sense_join", "sense_frame"],
             "Both probes are read in parallel; the two values are joined into one frame.",
             {"sense_start": (0, 0), "sense_fork": (1, 0), "sense_temp": (2, 0), "sense_humid": (2, 1),
              "sense_join": (3, 0), "sense_frame": (4, 0)},
             [("sense_start", "sense_fork", ""), ("sense_fork", "sense_temp", ""), ("sense_fork", "sense_humid", ""),
              ("sense_temp", "sense_join", "temperature"), ("sense_humid", "sense_join", "humidity"),
              ("sense_join", "sense_frame", "both readings")])
