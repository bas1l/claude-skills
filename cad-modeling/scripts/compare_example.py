#!/usr/bin/env python3
"""Example for the design-sketch-compare procedure: a generic wall bracket with one
open decision (how it is fixed to the wall) and three options. All dimensions are
INVENTED for illustration. Usage: python compare_example.py <out_dir>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from compare_sheet import Option, draw_sheet, build_pdf, ref_poly, new_poly, warn_poly, dim

def wall(ax):
    ref_poly(ax, [(-20, -10), (0, -10), (0, 60), (-20, 60)])   # reference: wall (grey)

def a(ax):  # screw-on plate
    wall(ax); new_poly(ax, [(0, 0), (4, 0), (4, 50), (0, 50)]); new_poly(ax, [(4, 0), (44, 0), (44, 4), (4, 4)])
    dim(ax, (0, -6), (44, -6), "44"); dim(ax, (50, 0), (50, 50), "50", off=2)
def b(ax):  # hook over rail
    wall(ax); ref_poly(ax, [(0, 36), (6, 36), (6, 42), (0, 42)])
    new_poly(ax, [(6, 20), (10, 20), (10, 46), (-1, 46), (-1, 42), (6, 42)]); new_poly(ax, [(10, 20), (44, 20), (44, 24), (10, 24)])
    dim(ax, (10, 14), (44, 14), "34")
def c(ax):  # adhesive pad
    wall(ax); new_poly(ax, [(0, 10), (2, 10), (2, 50), (0, 50)]); new_poly(ax, [(2, 10), (44, 10), (44, 14), (2, 14)])
    warn_poly(ax, [(0, 50), (2, 50), (2, 58), (0, 58)])
    dim(ax, (50, 10), (50, 50), "40", off=2)

opts = [
 Option("Option A", "screw-on plate", a, ["plate 44 x 50 x 4 mm", "2 screws M4"],
        ["holds 5 kg+ (estimate)", "position adjustable before tightening", "no wall residue besides holes"],
        ["drills holes in the wall", "needs a wall plug", "screw heads show"]),
 Option("Option B", "hook over rail", b, ["hook 6 mm deep", "needs rail 6 mm"],
        ["tool-free fit and removal", "no holes (rail exists)", "no extra hardware"],
        ["only works on a rail", "may rattle (judgement)", "load limited by hook root"]),
 Option("Option C", "adhesive pad", c, ["pad 40 x 44 mm", "no hardware"],
        ["fastest to install", "no holes", "no extra hardware"],
        ["fails on rough or warm walls", "removal leaves residue (judgement)", "holds under 1 kg (estimate)"]),
]
out = sys.argv[1]
ps = draw_sheet(opts, "01-wall-fixing", "Decision 1: how the bracket is fixed to the wall (EXAMPLE, invented dimensions)",
                "side view, same scale for all options; grey = reference (wall, rail), blue = new part, orange = keep-out; mm",
                (-22, 62), (-14, 64), out,
                basis="Basis: pros/cons marked (estimate) or (judgement) are not measured; numbers under panels come from the drawn geometry.")
build_pdf([p for p in ps if p.endswith(".png")], os.path.join(out, "comparison-sheets.pdf"))
print("\n".join(ps))
