import cadquery as cq
import math

PARAMS = {
    "length": 400.0,
    "body_exp": 3.0,        # base superellipse exponent of the cross-sections
    "hump_exp_gain": 0.5,   # squarer shoulders on the middle hump
    "hump_exp_x": -42.0, "hump_exp_w": 42.0,
    "rear_exp_drop": 0.18,  # slightly rounder rear block
    "body_pts": 32,
    # white dome
    "dome_x": -103.0, "dome_z": 136.0,
    "dome_rx": 37.5, "dome_ry": 35.0, "dome_rz": 42.5,
    # orange side cylinders
    "cyl_x": 82.0, "cyl_z": 81.5, "cyl_r": 20.8,
    "cyl_y0": 40.0, "cyl_y1": 120.0,
    # blue swept wings
    "wing_y0": 40.0, "wing_y1": 190.0,
    "wing_root_x": 22.0, "wing_tip_x": -45.0,
    "wing_root_z": 73.0, "wing_tip_z": 77.0,
    "wing_root_chord": 48.0, "wing_tip_chord": 28.0,
    "wing_root_th": 17.0, "wing_tip_th": 10.5,
}

# x, top z, bottom z, half width, taper (positive = narrower at the top)
STATIONS = [
    (-200.0,  88.0, 60.0,  19.0,  0.00),
    (-198.0, 104.0, 44.0,  39.5, -0.02),
    (-193.0, 118.0, 29.0,  55.0, -0.04),
    (-185.0, 129.5, 16.5,  67.5, -0.06),
    (-174.0, 136.5,  7.0,  76.5, -0.08),
    (-160.0, 138.5,  1.8,  82.0, -0.09),
    (-143.0, 131.5,  0.0,  83.5, -0.10),
    (-124.0, 121.5,  0.0,  85.0, -0.10),
    (-104.0, 127.0,  0.0,  89.0, -0.10),
    (-84.0,  141.0,  0.0,  97.0, -0.10),
    (-63.0,  155.0,  0.0, 106.0, -0.10),
    (-42.0,  162.0,  1.0, 110.0, -0.10),
    (-24.0,  151.5,  5.0, 103.0, -0.08),
    (-6.0,   127.0, 10.5,  88.0, -0.04),
    (12.0,   107.0, 15.5,  74.0,  0.00),
    (30.0,   101.0, 18.5,  66.0,  0.04),
    (50.0,   111.0, 20.5,  64.0,  0.08),
    (72.0,   132.0, 21.5,  66.5,  0.12),
    (94.0,   150.0, 22.0,  72.0,  0.15),
    (115.0,  157.0, 22.5,  76.5,  0.17),
    (134.0,  151.0, 23.5,  77.5,  0.17),
    (152.0,  137.5, 25.5,  75.0,  0.15),
    (168.0,  119.5, 28.8,  70.0,  0.12),
    (181.0,  101.5, 33.5,  62.0,  0.08),
    (191.0,   85.0, 40.0,  50.5,  0.04),
    (197.5,   73.0, 48.0,  35.0,  0.00),
    (200.0,   65.5, 55.0,  18.0,  0.00),
]


def section_exponent(x, p):
    """Smoothly varying squareness of the cross-section along X."""
    g = math.exp(-((x - p["hump_exp_x"]) / p["hump_exp_w"]) ** 2)
    rear = 1.0 / (1.0 + math.exp((x + 125.0) / 12.0))
    return p["body_exp"] + p["hump_exp_gain"] * g - p["rear_exp_drop"] * rear


def section_wire(x, top, bot, hw, taper, n_exp, n_pts):
    zc = 0.5 * (top + bot)
    hz = 0.5 * (top - bot)
    pts = []
    for i in range(n_pts):
        a = 2.0 * math.pi * i / n_pts
        c, s = math.cos(a), math.sin(a)
        r = (abs(c) ** n_exp + abs(s) ** n_exp) ** (-1.0 / n_exp)
        u, v = r * c, r * s
        pts.append(cq.Vector(x, hw * u * (1.0 - taper * v), zc + hz * v))
    edge = cq.Edge.makeSpline(pts, periodic=True)
    return cq.Wire.assembleEdges([edge])


def make_body(p):
    k = p["length"] / 400.0

    def wires(n_pts):
        return [
            section_wire(x * k, t, b, w, tp, section_exponent(x, p), n_pts)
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
    return (cq.Workplane("XY").box(p["length"], 170, 140)
            .edges().fillet(45).translate((0, 0, 70)))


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
            .translate((p["dome_x"], 0, p["dome_z"] + 4)))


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
    return (cq.Workplane("XY").polyline(pts).close().extrude(th)
            .translate((0, 0, p["wing_root_z"] - th / 2.0)))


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
            parts[name] = fn()
        except Exception:
            pass
    return parts
