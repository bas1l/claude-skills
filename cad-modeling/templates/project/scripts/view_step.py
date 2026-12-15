"""Display only: show an already built STEP file in the OCP CAD Viewer. Builds nothing and writes nothing.

Usage (start the viewer in VS Code first):  python scripts/view_step.py outputs/remote/assembly.step
Build and check on the compute runner if one is configured, pull the STEP, then view it here.
Do not add build or check code to this file: the compute guard allows it only while it is byte-for-byte this template.
"""
import sys

from build123d import import_step
from ocp_vscode import find_and_set_port, show

if len(sys.argv) != 2:
    sys.exit("usage: view_step.py FILE.step")
shape = import_step(sys.argv[1])
try:
    find_and_set_port()
except Exception:
    sys.exit("[viewer not running] start the OCP CAD Viewer in VS Code, then run this again")
show(shape)
