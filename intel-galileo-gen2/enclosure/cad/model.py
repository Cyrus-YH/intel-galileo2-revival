"""Generate the Galileo Gen 2 V6.1 enclosure and check the reference envelopes."""

import FreeCAD as A, Part, Mesh, MeshPart
import math
from pathlib import Path

V = A.Vector
if not __debug__:
    raise RuntimeError("Run without -O so that the geometric checks are enabled.")
root = Path(__file__).resolve().parents[1] / "build"
root.mkdir(exist_ok=True)
D = A.newDocument("GalileoG2V6_1")
# PCB origin at front left, Ethernet on the rear edge. All lengths in mm.
W, H = 123.8, 72.0
dx, dy = 113.8, 63.5
holes = [(x, y) for x in (4.25, 4.25 + dx) for y in (4.25, 4.25 + dy)]
floor, seat, pcb, seam, roof, cap = 2.4, 16.4, 1.6, 14.4, 33.5, 2.4
board_top = seat + pcb
clearance = 3.5


def obj(t, name):
    o = D.addObject("Part::" + t, t)
    o.Label = name
    return o


def box(n, x, y, z, a, b, h, r=0):
    o = obj("Box", n + " size" if r else n)
    o.Length = a
    o.Width = b
    o.Height = h
    o.Placement = A.Placement(V(x, y, z), A.Rotation())
    if not r:
        return o
    f = obj("Fillet", n)
    f.Base = o
    f.Edges = [(i, r, r) for i in (1, 3, 5, 7)]
    o.Visibility = False
    return f


def pin(n, x, y, z, d, h):
    o = obj("Cylinder", n)
    o.Radius = d / 2
    o.Height = h
    o.Placement = A.Placement(V(x, y, z), A.Rotation())
    return o


def union(n, items):
    o = obj("MultiFuse", n)
    o.Shapes = items
    o.Refine = True
    for i in items:
        i.Visibility = False
    return o


def cut(n, a, b):
    o = obj("Cut", n)
    o.Base = a
    o.Tool = b
    o.Refine = True
    a.Visibility = b.Visibility = False
    return o


edge_step = 1.8  # B1-B3 measured from recessed right edge
measurements = [
    ("RJ45", True, 11, 97, 17.2, 14.2, 13, 2),
    ("Micro USB", True, 39, 75, 13, 5.2, 3, 1),
    ("USB A", True, 55, 53, 16.8, 9, 7.5, 1),
    ("DC barrel", False, 39, 24.5, 11.6, 12, 10.5, 1),
    ("microSD", False, 21, 38, 15, 3.6, 1.5, 0),
]
ports = []
for n, rear, a, r, w, h, t, p in measurements:
    b = round((W - edge_step if rear else H) - a - r, 3)
    assert b > 0 and w >= b + 1.99 and h >= t + 1
    ports.append((n, rear, a + b / 2, w, h, b, t, p))
# Right edge dimensions estimated from 2188-03. Offset the two 45-degree ramps normally.
gap, wall = 0.30, 3.0
run0, run1 = 12.4, 48.6


def contour(n, offset, z, height):
    x = W - edge_step
    r = offset * (2**0.5 - 1)
    pts = [
        (-offset, -offset),
        (x + offset, -offset),
        (x + offset, run0 - r),
        (W + offset, run0 + edge_step - r),
        (W + offset, run1 - edge_step + r),
        (x + offset, run1 + r),
        (x + offset, H + offset),
        (-offset, H + offset),
    ]
    poly = [V(a, b, z) for a, b in pts + [pts[0]]]
    f = obj("Feature", n)
    f.Shape = Part.Face(Part.makePolygon(poly)).extrude(V(0, 0, height))
    return f


fasteners = [holes[1], holes[2]]
board_gap = gap
rim = 1.60
joint_gap = head_gap = 0.30
step = board_top - seam


def rounded(n, d, z, h, r):
    raw = contour(n + " outline", d, z, h)
    shape = raw.Shape
    edges = [
        e
        for e in shape.Edges
        if e.BoundBox.ZLength > h - 0.01
        and (e.CenterOfMass.y < 0 or e.CenterOfMass.y > H)
    ]
    assert len(edges) == 4
    raw.Shape = shape.makeFillet(r, edges)
    return raw


def shell(n, z, top, lo, hi, inside):
    return cut(
        n,
        rounded(n + " exterior", 3.4, z, top - z, 3.6),
        contour(n + " interior", inside, lo, hi - lo),
    )


base = shell("Tray", 0, seam, floor, seam + 1, gap)
lip = cut(
    "Registration",
    rounded("Lead outside", rim, seam - 0.3, step + 0.3, 1.55),
    contour("ThinFrame bore", gap, seam - 0.6, step + 1),
)
D.recompute()
# Chamfer entire external contour including both shoulders of right extension.
face = max(
    [q for q in lip.Shape.Faces if abs(q.BoundBox.ZMin - board_top) < 1e-6],
    key=lambda q: q.Area,
)
lead = obj("Feature", "0.4 mm assembly lead")
lead.Shape = lip.Shape.makeChamfer(0.4, face.OuterWire.Edges)
lip.Visibility = False
breaks = []
for n, rear, c, w, h, *_ in ports:
    a = c - w / 2 - 0.3
    breaks.append(
        box(
            n + " lip interruption",
            a if rear else -4,
            H - 1 if rear else a,
            seam - 0.05,
            w + 0.6 if rear else 5,
            5 if rear else w + 0.6,
            step + 1,
        )
    )
lip = cut("Interrupted lead", lead, union("Interface gaps", breaks))
# The outer ledges rise through the U openings, leaving 0.30 at each end.
sills = []
sill_z = board_top - 0.4
for n, rear, c, w, h, *_ in ports:
    width = w - 2 * joint_gap
    start = c - width / 2
    depth = 3.4 - gap
    sill = box(
        n + " raised sill",
        start if rear else -3.4,
        H + gap if rear else start,
        seam - 0.2,
        width if rear else depth,
        depth if rear else width,
        sill_z - seam + 0.2,
    )
    sills.append(sill)
# Small corner lands at the unused holes, no fasteners.
pads = [
    box(
        "Front left support", -0.65, -0.65, floor - 0.2, 6.35, 6.35, seat - floor + 0.2
    ),
    box("Rear right support", 116.3, 66.3, floor - 0.2, 6.35, 6.35, seat - floor + 0.2),
]
base = union(
    "Registered base",
    [base, lip]
    + sills
    + pads
    + [
        pin("M3 bearing " + str(i), x, y, floor - 0.2, 8.0, seat - floor + 0.2)
        for i, (x, y) in enumerate(fasteners)
    ],
)
tools = []
for i, (x, y) in enumerate(fasteners):
    tools.append(pin("M3 through " + str(i), x, y, -1, clearance, seat + 2))
    nut = obj("Prism", "M3 hex recess " + str(i))
    nut.Polygon = 6
    nut.Circumradius = 5.9 / math.sqrt(3)
    nut.Height = 4.8
    nut.Placement = A.Placement(V(x, y, -1), A.Rotation())
    tools.append(nut)
tools += [
    box("Air inlet", x, 25, -1, 3.6, 22, 5, 1.75)
    for x in (13, 20, 27, 34, 89, 96, 103, 110)
]
base = cut("01  |  Base", base, union("M3 seats and vents", tools))
lid = shell("Cover", seam, roof + cap, seam - 1, roof, 1.0)
pocket = rounded(
    "Matching relief", rim + joint_gap, seam - 1, step + head_gap + 1, 1.55 + joint_gap
)
lid = cut("Matched rebate", lid, pocket)
lid = union(
    "Diagonal sleeves",
    [lid]
    + [
        pin("Sleeve " + str(i), x, y, board_top, 6.6, roof - board_top + 0.2)
        for i, (x, y) in enumerate(fasteners)
    ],
)
tools = [
    pin("M3 lid " + str(i), x, y, seam, clearance, roof + cap - seam + 1)
    for i, (x, y) in enumerate(fasteners)
]
for n, rear, c, w, h, *_ in ports:
    z = board_top + h
    a = c - w / 2
    tool = box(
        n + " opening",
        a if rear else -5,
        72.6 if rear else a,
        seam - 1,
        w if rear else 5,
        5 if rear else w,
        z - seam + 1,
    )
    D.recompute()
    edges = [
        (i, 0.65, 0.65)
        for i, e in enumerate(tool.Shape.Edges, 1)
        if abs(e.BoundBox.ZMin - z) < 0.001
        and (e.BoundBox.YLength if rear else e.BoundBox.XLength) > 4
    ]
    assert len(edges) == 2
    fil = obj("Fillet", n + " R0.65 shoulders")
    fil.Base = tool
    fil.Edges = edges
    tool.Visibility = False
    tools.append(fil)
for n, x, y, w, h, r in [
    ("Digital", 71.5, 57, 50.4, 6, 1),
    ("Power and analog", 80.5, 7.5, 41.2, 5.8, 1),
    ("ICSP", 116.4, 31.4, 7.6, 10, 1),
    ("Console", 28.7, 49.2, 6.2, 18.4, 1),
    ("Reboot", 23, 0, 6, 5, 2),
    ("Reset", 83.5, 0, 6, 4.8, 2),
    ("Status", 50, 65, 16, 3.4, 1.6),
]:
    tools.append(box(n, x, y, roof - 1, w, h, cap + 2, r))
# Fan offset to the left of CPU. Leave access to the two header rows.
fx, fy = 54.5, 34.5
fan_side, fan_pitch, fan_depth = 30, 24, 10
lift = 1.2
fan_z = roof - lift - fan_depth
fan_holes = [(fx + i * fan_pitch / 2, fy + i * fan_pitch / 2) for i in (-1, 1)]
pads = [pin("M3 raised seat", x, y, roof - lift, 6.4, lift + 0.2) for x, y in fan_holes]
pads.extend(
    pin("Solid anti-rock rest", fx + i * 12, fy - i * 12, roof - lift, 5.6, lift + 0.2)
    for i in (-1, 1)
)
lid = union("Raised 3010 mounts", [lid] + pads)
tools += [
    pin("Fan M3 diagonal", x, y, roof - lift - 1, 3.5, cap + lift + 2)
    for x, y in fan_holes
]
# Rounded intake slots with a nominal 26.8 mm circular boundary
for i in range(-3, 4):
    off = 3.85 * i
    length = 2 * ((13.4 - 1.4) ** 2 - off**2) ** 0.5 + 2.8
    tools.append(
        box(
            "Fan grille " + str(i),
            fx + off - 1.4,
            fy - length / 2,
            roof - 1,
            2.8,
            length,
            cap + 2,
            1.38,
        )
    )
for i in range(10):
    tools.append(box("RAM exhaust", 122, 10 + i * 5.4, board_top + 1, 7, 3.2, 11.6))
for i in range(5):
    tools.append(box("Front outlet", 88 + i * 5.4, -4, board_top + 1, 3.2, 4, 11.6))
for i in range(4):
    tools.append(
        box("Memory outlet", 94 + 4.9 * i, 23, roof - 1, 2.9, 23, cap + 2, 1.4)
    )
lid = cut("02  |  Vented cover", lid, union("Ports and ventilation", tools))
refs = []


def ref(n, x, y, z, w, h, t):
    o = box("REF  |  " + n, x, y, z, w, h, t)
    refs.append(o)
    return o


bare = cut(
    "REF  |  ThinFrame PCB with mounting holes",
    contour("PCB", 0, seat, pcb),
    union(
        "PCB holes", [pin("Nominal hole", x, y, seat - 1, 4, pcb + 2) for x, y in holes]
    ),
)
refs.append(bare)
back = ref("Rear socket 11 mm", 48, 0, seat - 11, 34, 11, 11)
heats = []
for k, (x, y) in enumerate([(76, 32), (100, 38), (100, 26), (23, 36)]):
    ref("Package allowance " + str(k), x - 4.5, y - 4.5, board_top, 9, 9, 3)
    heats.append(ref("Sink " + str(k), x - 4.5, y - 4.5, board_top + 3, 9, 9, 5))
fan = ref(
    "3010 fan",
    fx - fan_side / 2,
    fy - fan_side / 2,
    fan_z,
    fan_side,
    fan_side,
    fan_depth,
)
# Low profile heads extend 2 mm beyond the fan frame
for k, (x, y) in enumerate(fan_holes):
    refs.append(pin("REF  |  Low head " + str(k), x, y, fan_z - 2, 6.4, 2))
for n, rear, c, w, h, b, t, p in ports:
    if rear:
        ref(n, c - b / 2, H + p - 16, board_top, b, 16, t)
    else:
        ref(n, -p, c - b / 2, board_top, 11, b, t)
D.recompute()


def check(o):
    assert o.Shape.isValid() and len(o.Shape.Solids) == 1, (o.Label, o.State)
    return o.Shape


log = ["Center / inferred width / cut width / cut height in mm"]
for n, rear, c, w, h, b, t, p in ports:
    log.append("%s %.2f / %.2f / %.2f / %.2f" % (n, c, b, w, h))
assert min(fan_z - board_top - 2.5, fan_z - board_top - 2 - 0.5) > 1.799
log.append("C3 and C4 nominal clearance 1.8 mm each, with 2 mm head height.")
# Exact front-left sections to check the fit with minimal filament.
section = Part.makeBox(19, 19, 50, V(-4, -4, -1))
samples = []
for obj0, tag in [(base, "Tray"), (lid, "Lid")]:
    sample = obj("Feature", "TEST  |  " + tag + " joint sample")
    sample.Shape = obj0.Shape.common(section).removeSplitter()
    sample.Visibility = False
    samples.append(sample)
coupon = obj("Feature", "TEST  |  L-shaped port gauge")
coupon.Shape = lid.Shape.common(
    Part.makeBox(78, 10, 50, V(-4, 66, 0)).fuse(Part.makeBox(11, 64, 50, V(-4, 12, 0)))
).removeSplitter()
for o, name in [
    (coupon, "PortCheck"),
    (samples[0], "SampleBase"),
    (samples[1], "SampleCover"),
    (base, "Base"),
    (lid, "Cover"),
]:
    sh = check(o).copy()
    if o in (coupon, lid, samples[1]):
        sh.rotate(V(), V(1, 0, 0), 180)
    b = sh.BoundBox
    sh.translate(V(-b.XMin, -b.YMin, -b.ZMin))
    mesh = MeshPart.meshFromShape(
        Shape=sh, LinearDeflection=0.04, AngularDeflection=0.16, Relative=False
    )
    path = str(root / (name + ".stl"))
    mesh.write(path)
    m = Mesh.Mesh(path)
    assert m.isSolid() and not m.hasNonManifolds() and not m.hasSelfIntersections(), (
        name
    )
    log.append(
        "%s  %.2f x %.2f x %.2f mm  %.2f cm3  %d triangles, closed manifold"
        % (name, b.XLength, b.YLength, b.ZLength, sh.Volume / 1000, m.CountFacets)
    )
assert base.Shape.common(lid.Shape).Volume < 1e-5
for n, rear, c, w, h, *_ in ports:
    for side in (-1, 1):
        for z, dx, expected in [
            (17.58, 0, True),
            (17.62, 0, False),
            (16, w / 2 - 0.32, True),
            (16, w / 2 - 0.28, False),
        ]:
            x = c + side * dx
            pt = V(x if rear else -3.2, 75.2 if rear else x, z)
            assert base.Shape.isInside(pt, 1e-6, False) == expected, (n, pt)
log.append(
    "PASS five sills: top Z17.6, rise 3.2 above seam, 0.4 below PCB top, 0.30 per side."
)

board = bare.Shape
for o in (base, lid):
    assert board.common(o.Shape).Volume < 1e-5
assert abs(back.Shape.distToShape(base.Shape)[0] - gap) < 0.001
log.append(
    "No volume overlap: tray, cover, nominal bare PCB. Ports and real components require physical verification."
)
for i, r in enumerate(refs):
    for other in [base, lid] + refs[:i]:
        v = r.Shape.common(other.Shape).Volume
        assert v < 1e-5, (r.Label, other.Label, v)
assert all(fan.Shape.distToShape(h.Shape)[0] > 1.99 for h in heats)
assert abs(fan_z - board_top - 4.3) < 0.001
for x, y in fan_holes:
    assert (
        lid.Shape.common(Part.makeCylinder(1.74, 6, V(x, y, roof - lift - 0.1))).Volume
        < 1e-5
    )
    assert (
        abs(
            lid.Shape.common(Part.makeCylinder(3.2, lift, V(x, y, roof - lift))).Volume
            - 3.14159265 * (3.2**2 - 1.75**2) * lift
        )
        < 0.001
    )
log.append(
    "Diagonal M3 pair verified, 24 x 24 pitch, 1.2 mm integral raised seats, two solid rests."
)
assert abs(back.Shape.BoundBox.ZMin - floor - 3) < 0.001
log.append(
    "Socket to floor 3 mm. Fan underside 4.3 mm above PCB. Sink tops 8 mm above PCB. CPU sink and fan have 2 mm XY separation."
)
log.append(
    "Checked reference envelopes: PCB, 11 mm socket, 3 mm packages, 9x9x5 mm sinks and fan, two low heads and five connector envelopes. No volumetric intersections."
)
# Test the allowable in-plane motion and verify the positive stop beyond it.
for direction in (V(1, 0, 0), V(-1, 0, 0), V(0, 1, 0), V(0, -1, 0)):
    for shift, blocked in ((board_gap - 0.02, False), (board_gap + 0.02, True)):
        shifted = board.copy()
        shifted.translate(direction * shift)
        assert (shifted.common(base.Shape).Volume > 1e-5) == blocked
    for shift, blocked in ((joint_gap - 0.02, False), (joint_gap + 0.02, True)):
        moved = lid.Shape.copy()
        moved.translate(direction * shift)
        assert (moved.common(base.Shape).Volume > 1e-5) == blocked, (direction, shift)
for z in [0.15, 1, 2.8, 3.6, 8, 14]:
    moved = lid.Shape.copy()
    moved.translate(V(0, 0, z))
    assert moved.common(base.Shape).Volume < 1e-5
    for r in refs:
        if r == fan or "Low head" in r.Label:
            continue
        assert moved.common(r.Shape).Volume < 1e-5, (z, r.Label)
for x, y in fasteners:
    bolt = Part.makeCylinder(1.745, 38, V(x, y, 0))
    for q in [base, lid, bare]:
        assert q.Shape.common(bolt).Volume < 1e-5
    assert base.Shape.isInside(V(x + 1.77, y, 10), 1e-6, False)
    assert lid.Shape.isInside(V(x + 1.77, y, 25), 1e-6, False)
log.append(
    "Opposing M3 pair, D3.50 bores, hex AF5.9 x 3.8, nominal 35 mm screws. Four-way PCB and lid shift: 0.28 free, 0.32 stopped. Lid insertion checked at 6 heights."
)
for o in D.Objects:
    o.Visibility = o in (lid, base)
if A.GuiUp:
    import FreeCADGui as G

    for o, c in [(base, (0.10, 0.23, 0.30)), (lid, (0.67, 0.84, 0.88))]:
        o.ViewObject.ShapeColor = c
        o.ViewObject.LineColor = (0.11, 0.19, 0.22)
        o.ViewObject.LineWidth = 1.0
        o.ViewObject.DisplayMode = "Flat Lines"
    for r in refs:
        r.ViewObject.ShapeColor = (0.15, 0.40, 0.65) if r == bare else (0.4, 0.45, 0.5)
        r.ViewObject.Transparency = 45
    view = G.activeDocument().activeView()
    G.updateGui()
    cam = A.Rotation(V(-1, -1, 0), V(1, -1, 2), V(-0.75, 1, 1.15), "ZXY")
    pos = V(61.9, 36, 17.95) + cam.multVec(V(0, 0, 300))
    view.setCamera(
        "OrthographicCamera { position %f %f %f orientation %f %f %f %f nearDistance 100 farDistance 500 focalDistance 300 height 158 }"
        % (pos.x, pos.y, pos.z, cam.Axis.x, cam.Axis.y, cam.Axis.z, cam.Angle)
    )
    G.updateGui()

D.recompute()
D.saveAs(str(root / "Galileo_Gen2_V6_1_3010.FCStd"))
(root / "validation.txt").write_text("\n".join(log) + "\n", encoding="utf8")
print("\n".join(log))
