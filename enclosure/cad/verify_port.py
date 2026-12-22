"""Reopen a model and check both RJ45 shoulders and plug clearance."""

import argparse
import FreeCAD as A, Part
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run without -O so that the geometric checks are enabled.")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument(
    "--rebuilt",
    action="store_true",
    help="Read the local build instead of the shipped CAD file.",
)
args = parser.parse_args()
root = Path(__file__).resolve().parents[1] / ("build" if args.rebuilt else "cad")
d = A.openDocument(str(root / "Galileo_Gen2_V6_1_3010.FCStd"))
d.recompute()
s = d.getObjectsByLabel("02  |  Vented cover")[0].Shape
for y in [73.1, 74.8]:
    for x, z, solid in [
        (9.38, 24, True),
        (9.42, 24, False),
        (26.58, 24, False),
        (26.62, 24, True),
        (18, 32.18, False),
        (18, 32.22, True),
    ]:
        assert s.isInside(A.Vector(x, y, z), 1e-6, False) == solid, (x, y, z)
assert s.common(Part.makeBox(16, 6, 13, A.Vector(10, 71, 18))).Volume < 1e-6
print(
    "PASS RJ45 X 9.4 to 26.6 mm, Z top 32.2 mm. Centered 16 x 13 mm plug envelope is clear."
)
