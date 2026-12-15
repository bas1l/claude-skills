"""Tests for the optional joint and section libraries (copied to tests/ by the bootstrap with --with joints,sections)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "cad"))

joints = pytest.importorskip("joints")
sections = pytest.importorskip("sections")


@pytest.mark.parametrize("preset", ["disc15x4", "disc20x5", "disc25x7"])
def test_carrier_fits_envelope(preset):
    s = joints.JointSpec(preset=preset)
    c = joints.carrier(s)
    bb = c.bounding_box()
    assert bb.size.X <= s.carrier_l + 1e-6 and bb.size.Z <= s.carrier_t + 1e-6 and bb.size.Y <= joints.w_bottom(s) + 1e-6
    assert joints.carrier_geometry(s).pocket_wall_min >= s.pocket_min_wall
    assert c.is_valid


def test_carrier_slot_no_overlap():
    s = joints.JointSpec()
    g = joints.geometry(s)
    male, female = joints.male_boss(s, g), joints.female_cutter(s, g)
    c = joints.carrier(s)
    assert ((joints.carrier_location_male(s, g) * c) & male).volume < 1e-3
    assert (joints.carrier_location_female(s, g) * c - female).volume < 1e-3


def test_retention_is_labelled_estimate():
    s = joints.JointSpec(presets={**joints.DISC_PRESETS, "rated": joints.MagnetSpec("r", 8, 3.8, 1, pull_n=4.4)}, preset="rated",
                         n_positions=4, stack=2)
    r = joints.estimate_retention(s)
    assert r["estimate"] is True
    assert r["moment_ratio"] < 1.0, "small ring magnets alone must not be credited with the bending load"


def test_magnet_budget():
    s = joints.JointSpec(n_positions=4, stack=2)
    assert joints.magnet_budget(s, 8, {"disc20x5": 40})["short"] == 24


def test_section_loft_and_lip():
    rows = [(0.0, 0, 0, 20, 14, 90, 2.1, 0.003), (10.0, 0, 0, 19, 13.5, 90, 2.1, 0.003), (20.0, 0, 0, 18, 13, 90, 2.1, 0.003)]
    shell = sections.cradle_shell(rows, 0.35, 3.0, 0.5)
    assert shell.is_valid and shell.volume > 0
    y = sections.lip_y(rows[0], 1, 0.35, 0.5)
    assert -14 < y < 14
