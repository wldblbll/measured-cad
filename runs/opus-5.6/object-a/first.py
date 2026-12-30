import cadquery as cq
import math

PARAMS = {
    "length": 400.0,
    "body_exp": 3.0,        # superellipse exponent of the cross-sections
    "body_pts": 32,
    # white dome
    "dome_x": -104.0, "dome_z": 142.0,
    "dome_rx": 38.0, "dome_ry": 34.5, "dome_rz": 43.0,
    # orange side cylinders
    "cyl_x": 83.0, "cyl_z": 81.0, "cyl_r": 20.0,
    "cyl_y0": 40.0, "cyl_y1": 121.0,
    # blue swept wings
    "wing_y0": 40.0, "wing_y1": 191.0,
    "wing_root_x": 17.0, "wing_tip_x": -45.0,
    "wing_root_z": 72.0, "wing_tip_z": 77.0,
    "wing_root_chord": 46.0, "wing_tip_chord": 29.0,
    "wing_root_th": 17.0, "wing_tip_th": 11.5,
}

# x, top z, bottom z, half width, taper (positive = narrower at the top)
STATIONS = [
    (-200.0,  86.0, 62.0,  18.0,  0.00),
    (-198.0, 100.0, 46.0,  38.0,  0.00),
    (-193.0, 114.0, 31.0,  54.0,  0.00),
    (-185.0, 127.0, 18.0,  67.0,  0.00),
    (-174.0, 135.5,  8.0,  77.0,  0.00),
    (-160.0, 138.0,  2.0,  84.0,  0.00),
    (-143.0, 131.0,  0.0,  86.0,  0.00),
    (-124.0, 121.0,  0.0,  87.0,  0.00),
    (-104.0, 127.0,  0.0,  91.0, -0.01),
    (-84.0,  141.0,  0.0,  99.0, -0.03),
    (-63.0,  155.0,  0.0, 108.0, -0.05),
    (-42.0,  162.0,  1.0, 113.0, -0.05),
    (-24.0,  151.0,  4.0, 105.0, -0.04),
    (-6.0,   126.0,  9.0,  89.0, -0.02),
    (12.0,   106.0, 14.0,  74.0,  0.00),
    (30.0,   100.0, 17.0,  66.0,  0.02),
    (50.0,   110.0, 19.0,  64.0,  0.05),
    (72.0,   131.0, 20.0,  67.0,  0.08),
    (94.0,   149.0, 21.0,  73.0,  0.10),
    (115.0,  155.0, 22.0,  78.0,  0.11),
    (134.0,  149.0, 23.5,  78.0,  0.11),
    (152.0,  136.0, 26.0,  73.5,  0.10),
    (168.0,  119.0, 30.0,  66.0,  0.08),
    (181.0,  100.0, 36.0,  56.0,  0.05),
    (191.0,   83.0, 43.0,  43.0,  0.03),
    (197.5,   72.0, 50.0,  28.0,  0.00),
    (200.0,   65.0, 56.0,  14.0,  0.00),
]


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
            section_wire(x * k, t, b, w, tp, p["body_exp"], n_pts)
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
