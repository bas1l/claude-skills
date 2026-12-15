"""Smoke tests for the CAD skeleton: params sane, parts valid, export watertight, fit checks pass."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for sub in ("cad", "scripts"):
    sys.path.insert(0, str(ROOT / sub))

import params as P  # noqa: E402


def test_params_sane():
    assert P.HAND in ("R", "L")
    assert P.MIN_WALL > 0 and P.WALL >= P.MIN_WALL
    for pair in P.FIT_PAIRS:
        assert pair[0] in P.PRINT_ROTATIONS, f"fit pair names a part that is not printable: {pair[0]}"
        assert pair[1] in P.REFERENCES, f"fit pair names unknown reference {pair[1]}"


def test_parts_build_and_are_valid():
    import assembly as AS
    p = AS.assemble()
    for name in P.PRINT_ROTATIONS:
        assert p[name].is_valid and p[name].volume > 0


def test_assembly_runs_headless():
    r = subprocess.run([sys.executable, "cad/assembly.py", "--no-show"], cwd=ROOT, capture_output=True, text=True)
    print(r.stdout, r.stderr)
    assert r.returncode == 0


def test_export_is_watertight():
    import assembly as AS
    from common import load_mesh
    paths = AS.export_all(AS.assemble())
    assert paths
    for path in paths.values():
        m = load_mesh(path)
        assert m.is_watertight and m.is_winding_consistent, f"{path} not watertight"


def test_fit_checks_pass():
    import check_fit
    assert check_fit.main([]) == 0
