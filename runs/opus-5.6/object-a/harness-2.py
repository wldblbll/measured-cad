import cadquery as cq
import math

# All dimensions below are in the "measured" frame (Z = 0 is the table); build()
# then applies one uniform scale so the object is PARAMS["length"] long, centred in X.
# The underside sits slightly above Z = 0, as the outlines show in every view.
PARAMS = {
    "length": 400.0,
    "raw_x_min": -200.0, "raw_x_max": 193.0, "raw_ground": 0.0,
    "exp_top": 3.1,         # superellipse exponent, upper half of the sections
    "exp_bot": 2.5,         # rounder lower half
    "belt": 0.46,           # relative height of the widest line
    "body_pts": 32,
    # white dome
    "dome_x": -107.0, "dome_z": 154.0,
    "dome_rx": 41.5, "dome_ry": 35.0, "dome_rz": 46.0,
    # orange side cylinders
    "cyl_x": 75.5, "cyl_z": 98.5, "cyl_r": 20.5,
    "cyl_y0": 37.0, "cyl_y1": 119.0,
    # blue swept wings
    "wing_y0": 43.0, "wing_y1": 190.5,
    "wing_root_x": 15.0, "wing_tip_x": -56.0,
    "wing_root_z": 73.5, "wing_tip_z": 96.0,
    "wing_root_chord": 48.0, "wing_tip_chord": 30.5,
    "wing_root_th": 17.5, "wing_tip_th": 11.5,
}

# x, top z, bottom z, half width, taper (positive = narrower at the top)
STATIONS = [
    (-200.0, 117.0, 62.0,  32.0, 0.00),
    (-197.0, 137.0, 44.0,  53.0, 0.00),
    (-190.0, 150.0, 31.0,  68.0, 0.00),
    (-179.0, 157.5, 21.5,  78.0, 0.00),
    (-164.0, 160.5, 15.5,  82.5, 0.00),
    (-146.0, 157.0, 12.0,  84.0, 0.00),
    (-126.0, 151.0, 10.5,  86.0, 0.00),
    (-105.0, 152.0, 10.0,  90.0, 0.00),
    (-84.0,  163.0, 10.0,  97.0, 0.01),
    (-62.0,  179.0, 10.5, 107.0, 0.02),
    (-42.0,  184.5, 12.0, 113.0, 0.02),
    (-24.0,  172.5, 15.0, 109.0, 0.02),
    (-6.0,   146.0, 19.5,  95.0, 0.01),
    (13.0,   128.0, 24.0,  77.0, 0.00),
    (32.0,   126.5, 27.5,  69.0, 0.00),
    (53.0,   140.5, 29.5,  67.5, 0.02),
    (74.0,   159.5, 30.5,  69.5, 0.04),
    (94.0,   173.5, 31.0,  73.0, 0.05),
    (114.0,  178.0, 32.0,  76.0, 0.06),
    (135.0,  168.0, 35.0,  75.0, 0.06),
    (153.0,  150.0, 41.5,  70.0, 0.05),
    (168.0,  132.0, 50.5,  61.0, 0.04),
    (180.0,  116.0, 60.0,  48.0, 0.02),
    (188.5,  104.0, 69.0,  33.0, 0.01),
    (193.0,   95.0, 77.0,  18.0, 0.00),
]


def section_wire(x, top, bot, hw, taper, p, n_pts):
    zc = bot + p["belt"] * (top - bot)
    pts = []
    for i in range(n_pts):
        a = 2.0 * math.pi * i / n_pts
        c, s = math.cos(a), math.sin(a)
        n_exp = p["exp_top"] if s >= 0 else p["exp_bot"]
        hz = (top - zc) if s >= 0 else (zc - bot)
        r = (abs(c) ** n_exp + abs(s) ** n_exp) ** (-1.0 / n_exp)
        u, v = r * c, r * s
        pts.append(cq.Vector(x, hw * u * (1.0 - taper * v), zc + hz * v))
    edge = cq.Edge.makeSpline(pts, periodic=True)
    return cq.Wire.assembleEdges([edge])


def make_body(p):
    def wires(n_pts):
        return [
            section_wire(x, t, b, w, tp, p, n_pts)
            for x, t, b, w, tp in STATIONS
        ]

    for n_pts, ruled in ((int(p["body_pts"]), False), (24, False), (24, True)):
        try:
            s = cq.Solid.makeLoft(wires(n_pts), ruled)
            if s.isValid() and abs(s.Volume()) > 1.0e6:
                return cq.Workplane("XY").newObject([s])
        except Exception:
            pass
    # last resort: simple rounded volume
    length = p["raw_x_max"] - p["raw_x_min"]
    xc = 0.5 * (p["raw_x_max"] + p["raw_x_min"])
    return (cq.Workplane("XY").box(length, 170, 140)
            .edges().fillet(45).translate((xc, 0, 85)))


def make_dome(p):
    try:
        m = cq.Matrix([
            [p["dome_rx"], 0, 0, p["dome_x"]],
            [0, p["dome_ry"], 0, 0],
            [0, 0, p["dome_rz"], p["dome_z"]],
        ])
        s = cq.Workplane("XY").sphere(1.0).val().transformGeometry(m)
        if s.isValid():
            return cq.Workplane("XY").newObject([s])
    except Exception:
        pass
    return (cq.Workplane("XY").sphere(p["dome_rx"])
            .translate((p["dome_x"], 0, p["dome_z"] + 3)))


def make_cylinder(p, side):
    h = p["cyl_y1"] - p["cyl_y0"]
    s = cq.Solid.makeCylinder(
        p["cyl_r"], h,
        cq.Vector(p["cyl_x"], side * p["cyl_y0"], p["cyl_z"]),
        cq.Vector(0, side, 0))
    return cq.Workplane("XY").newObject([s])


def wing_wire(x, y, z, chord, th):
    e = cq.Edge.makeEllipse(
        chord / 2.0, th / 2.0,
        pnt=cq.Vector(x, y, z),
        dir=cq.Vector(0, 1, 0),
        angle1=360.0, angle2=360.0,
        xdir=cq.Vector(1, 0, 0))
    return cq.Wire.assembleEdges([e])


def make_wing(p, side):
    try:
        root = wing_wire(p["wing_root_x"], side * p["wing_y0"], p["wing_root_z"],
                         p["wing_root_chord"], p["wing_root_th"])
        tip = wing_wire(p["wing_tip_x"], side * p["wing_y1"], p["wing_tip_z"],
                        p["wing_tip_chord"], p["wing_tip_th"])
        s = cq.Solid.makeLoft([root, tip], True)
        if s.isValid():
            return cq.Workplane("XY").newObject([s])
    except Exception:
        pass
    # fallback: swept plate
    a, b = p["wing_root_chord"] / 2.0, p["wing_tip_chord"] / 2.0
    pts = [
        (p["wing_root_x"] + a, side * p["wing_y0"]),
        (p["wing_tip_x"] + b, side * p["wing_y1"]),
        (p["wing_tip_x"] - b, side * p["wing_y1"]),
        (p["wing_root_x"] - a, side * p["wing_y0"]),
    ]
    th = p["wing_tip_th"]
    zm = 0.5 * (p["wing_root_z"] + p["wing_tip_z"])
    return (cq.Workplane("XY").polyline(pts).close().extrude(th)
            .translate((0, 0, zm - th / 2.0)))


def normalise(wp, p):
    """Centre along X, reference to the ground, scale uniformly to the target length."""
    k = p["length"] / (p["raw_x_max"] - p["raw_x_min"])
    xc = 0.5 * (p["raw_x_max"] + p["raw_x_min"])
    s = wp.val().translate(cq.Vector(-xc, 0, -p["raw_ground"])).scale(k)
    return cq.Workplane("XY").newObject([s])


def build(p):
    parts = {}
    makers = {
        "body": lambda: make_body(p),
        "dome": lambda: make_dome(p),
        "cylinder_left": lambda: make_cylinder(p, 1),
        "cylinder_right": lambda: make_cylinder(p, -1),
        "wing_left": lambda: make_wing(p, 1),
        "wing_right": lambda: make_wing(p, -1),
    }
    for name, fn in makers.items():
        try:
            parts[name] = normalise(fn(), p)
        except Exception:
            pass
    return parts
