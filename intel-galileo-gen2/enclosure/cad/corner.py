"""Export both right-corner fit samples from the freshly generated model."""

import FreeCAD as A, Part, MeshPart, Mesh
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run without -O so that the geometric checks are enabled.")
root = Path(__file__).resolve().parents[1] / "build"
V = A.Vector
d = A.openDocument(str(root / "Galileo_Gen2_V6_1_3010.FCStd"))
d.recompute()
clip = Part.makeBox(20, 25, 42, V(109, -4, -1))
for label, name in [("01  |  Base", "Base"), ("02  |  Vented cover", "Cover")]:
    s = d.getObjectsByLabel(label)[0].Shape
    assert s.isValid() and len(s.Solids) == 1
    if name == "Base":
        for x, y in [(4.25, 67.75), (118.05, 4.25)]:
            for h, inside in [(3.78, False), (3.82, True)]:
                assert s.isInside(V(x, y + 2.8, h), 1e-6, False) == inside
    t = s.common(clip).removeSplitter()
    assert t.isValid() and len(t.Solids) == 1
    if name == "Cover":
        t.rotate(V(), V(1, 0, 0), 180)
    b = t.BoundBox
    t.translate(V(-b.XMin, -b.YMin, -b.ZMin))
    path = str(root / ("Corner" + name + ".stl"))
    MeshPart.meshFromShape(
        Shape=t, LinearDeflection=0.035, AngularDeflection=0.15, Relative=False
    ).write(path)
    m = Mesh.Mesh(path)
    assert m.isSolid() and not m.hasNonManifolds() and not m.hasSelfIntersections()
    print(path, t.Volume / 1000)
