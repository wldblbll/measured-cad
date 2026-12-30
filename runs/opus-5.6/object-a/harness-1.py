import cadquery as cq
import math

# All dimensions below are in the "measured" frame; build() then applies a single
# uniform scale so that the object is PARAMS["length"] long, centred, on the ground.
PARAMS = {
    "length": 400.0,
    "raw_x_min": -194.0, "raw_x_max": 181.0, "raw_ground": 8.0,
    "body_exp": 3.0,        # superellipse exponent of the cross-sections
    "body_pts": 32,
    # white dome
    "dome_x": -107.0, "dome_z": 148.0,
    "dome_rx": 39.5, "dome_ry": 35.0, "dome_rz": 43.0,
    # orange side cylinders
    "cyl_x": 66.0, "cyl_z": 94.0, "cyl_r": 20.5,
    "cyl_y0": 35.0, "cyl_y1": 115.0,
    # blue swept wings
    "wing_y0": 40.0, "wing_y1": 186.0,
    "wing_root_x": 7.0, "wing_tip_x": -62.0,
    "wing_root_z": 69.5, "wing_tip_z": 90.5,
    "wing_root_chord": 46.0, "wing_tip_chord": 30.0,
    "wing_root_th": 17.0, "wing_tip_th": 11.5,
}

# x, top z, bottom z, half width, taper (positive = narrower at the top)
STATIONS = [
    (-194.0,  98.0, 64.0,  20.0,  0.00),
    (-192.3, 118.0, 44.0,  39.0,  0.00),
    (-188.5, 134.0, 29.0,  53.0,  0.00),
    (-182.0, 146.0, 19.0,  65.0,  0.00),
    (-173.0, 152.5, 12.0,  74.0,  0.00),
    (-161.0, 155.0,  9.0,  79.0,  0.00),
    (-144.0, 150.5,  8.0,  80.0,  0.00),
    (-125.0, 141.0,  8.0,  81.5,  0.00),
    (-105.0, 142.0,  8.0,  86.0,  0.00),
    (-85.0,  153.0,  8.0,  93.0,  0.00),
    (-65.0,  169.0,  8.0, 101.0,  0.01),
    (-46.0,  176.0,  9.0, 106.5,  0.02),
    (-29.0,  165.0, 12.0, 103.0,  0.02),
    (-12.0,  140.0, 17.0,  89.0,  0.01),
    (5.0,    123.0, 22.0,  73.0,  0.00),
    (23.0,   119.0, 27.0,  65.0,  0.00),
    (43.0,   132.0, 30.0,  63.5,  0.02),
    (63.0,   151.0, 31.5,  65.5,  0.04),
    (82.0,   165.0, 32.0,  69.0,  0.05),
    (101.0,  170.0, 32.0,  72.0,  0.06),
    (120.0,  163.5, 32.0,  72.5,  0.06),
    (138.0,  148.5, 33.0,  70.5,  0.06),
    (153.0,  131.5, 35.5,  65.5,  0.05),
    (165.0,  115.0, 40.5,  56.5,  0.04),
    (174.0,  100.0, 48.0,  43.0,  0.02),
    (179.3,   88.0, 57.0,  27.0,  0.00),
    (181.0,   80.0, 65.0,  14.0,  0.00),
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
    def wires(n_pts):
        return [
            section_wire(x, t, b, w, tp, p["body_exp"], n_pts)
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
    return (cq.Workplane("XY").box(length, 160, 135)
            .edges().fillet(45).translate((xc, 0, 76)))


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
    """Centre along X, put on the ground, scale uniformly to the target length."""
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
