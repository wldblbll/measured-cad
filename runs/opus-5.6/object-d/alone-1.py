import math
import cadquery as cq

PARAMS = {
    "length": 400.0,
    # ring
    "ring_x": 97.0, "ring_y": 8.0, "ring_z": 191.0,
    "ring_R": 57.0, "ring_r": 13.4,
    # white post
    "post_top_x": -10.0, "post_top_y": 0.0, "post_top_z": 187.0,
    "post_top_dx": 54.0, "post_top_dy": 46.0,
    "post_bot_x": -25.0, "post_bot_y": 0.0, "post_bot_z": 80.0,
    "post_bot_dx": 60.0, "post_bot_dy": 52.0,
    # red dome
    "dome_x": -98.0, "dome_y": 24.5, "dome_z": 137.0,
    "dome_rx": 38.5, "dome_ry": 34.0, "dome_rz": 45.0,
    # yellow peg (points to -Y)
    "peg_in_x": 40.0, "peg_in_y": -38.0, "peg_in_z": 77.0,
    "peg_in_w": 66.0, "peg_in_t": 21.0,
    "peg_out_x": 34.5, "peg_out_y": -93.0, "peg_out_z": 62.0,
    "peg_out_w": 34.0, "peg_out_t": 9.0,
}

# body stations: x, z bottom, z top, half width, superellipse exponent
STATIONS = [
    (-200.0, 54.0, 130.0, 56.0, 3.1),
    (-196.0, 36.0, 144.0, 70.0, 3.3),
    (-186.0, 16.0, 156.0, 82.0, 3.5),
    (-170.0, 4.5, 163.0, 87.5, 3.6),
    (-152.0, 0.5, 164.5, 88.5, 3.6),
    (-135.0, 0.8, 161.0, 86.0, 3.4),
    (-115.0, 8.5, 151.0, 78.0, 3.2),
    (-90.0, 25.0, 134.0, 64.0, 2.9),
    (-62.0, 41.0, 117.0, 50.0, 2.6),
    (-35.0, 48.0, 108.0, 43.0, 2.5),
    (-10.0, 48.0, 113.0, 46.0, 2.6),
    (20.0, 43.5, 131.0, 58.0, 2.8),
    (50.0, 40.0, 150.0, 70.0, 3.0),
    (80.0, 41.0, 165.0, 77.0, 3.2),
    (106.0, 44.0, 170.0, 79.0, 3.3),
    (130.0, 47.5, 164.0, 78.5, 3.3),
    (152.0, 51.5, 151.0, 77.0, 3.3),
    (172.0, 57.0, 137.0, 73.5, 3.2),
    (187.0, 65.0, 124.0, 67.5, 3.1),
    (196.0, 74.0, 113.0, 59.0, 3.0),
    (200.0, 83.0, 104.0, 49.0, 2.8),
]


def se(t, a, b, n):
    """Point on a superellipse of half axes a, b."""
    c, s = math.cos(t), math.sin(t)
    r = (abs(c) ** n + abs(s) ** n) ** (-1.0 / n)
    return a * r * c, b * r * s


def closed_wire(points):
    edge = cq.Edge.makeSpline([cq.Vector(*q) for q in points], periodic=True)
    return cq.Wire.assembleEdges([edge])


def section(center, a, b, n, plane, count=24):
    cx, cy, cz = center
    pts = []
    for i in range(count):
        u, v = se(2 * math.pi * i / count, a, b, n)
        if plane == "YZ":
            pts.append((cx, cy + u, cz + v))
        elif plane == "XZ":
            pts.append((cx + u, cy, cz + v))
        else:
            pts.append((cx + u, cy + v, cz))
    return closed_wire(pts)


def safe_loft(wires):
    for ruled in (False, True):
        try:
            s = cq.Solid.makeLoft(wires, ruled)
            if s.Volume() < 0:
                s = cq.Solid(s.wrapped.Reversed())
            if s.isValid() and s.Volume() > 1.0:
                return s
        except Exception:
            pass
    raise ValueError("loft failed")


def make_body(p):
    k = p["length"] / 400.0
    try:
        wires = [
            section((x * k, 0, (zb + zt) / 2.0), hw, (zt - zb) / 2.0, n, "YZ")
            for x, zb, zt, hw, n in STATIONS
        ]
        return cq.Workplane("XY").newObject([safe_loft(wires)])
    except Exception:
        rear = (cq.Workplane("XY").box(80, 176, 164)
                .edges().fillet(30).translate((-160 * k, 0, 82.5)))
        front = (cq.Workplane("XY").box(150, 157, 126)
                 .edges().fillet(35).translate((125 * k, 0, 106)))
        waist = (cq.Workplane("YZ").ellipse(43, 31).extrude(220)
                 .translate((-140, 0, 78)))
        return rear.union(waist).union(front)


def make_ring(p):
    t = cq.Solid.makeTorus(
        p["ring_R"], p["ring_r"],
        cq.Vector(p["ring_x"], p["ring_y"], p["ring_z"]),
        cq.Vector(0, 1, 0))
    return cq.Workplane("XY").newObject([t])


def make_post(p):
    c0 = (p["post_bot_x"], p["post_bot_y"], p["post_bot_z"])
    c1 = (p["post_top_x"], p["post_top_y"], p["post_top_z"])
    try:
        w0 = section(c0, p["post_bot_dx"] / 2, p["post_bot_dy"] / 2, 3.2, "XY")
        w1 = section(c1, p["post_top_dx"] / 2, p["post_top_dy"] / 2, 3.2, "XY")
        return cq.Workplane("XY").newObject([safe_loft([w0, w1])])
    except Exception:
        return (cq.Workplane("XY")
                .ellipse(p["post_top_dx"] / 2, p["post_top_dy"] / 2)
                .extrude(c1[2] - c0[2])
                .translate(((c0[0] + c1[0]) / 2, c0[1], c0[2])))


def make_dome(p):
    pos = cq.Vector(p["dome_x"], p["dome_y"], p["dome_z"])
    try:
        m = cq.Matrix([
            [p["dome_rx"], 0, 0, pos.x],
            [0, p["dome_ry"], 0, pos.y],
            [0, 0, p["dome_rz"], pos.z],
        ])
        ball = cq.Workplane("XY").sphere(1.0).val()
        s = ball.transformGeometry(m)
        if not s.isValid() or s.Volume() <= 0:
            raise ValueError("bad ellipsoid")
        return cq.Workplane("XY").newObject([s])
    except Exception:
        r = (p["dome_rx"] + p["dome_ry"] + p["dome_rz"]) / 3.0
        return cq.Workplane("XY").sphere(r).translate(pos.toTuple())


def make_peg(p):
    c0 = (p["peg_in_x"], p["peg_in_y"], p["peg_in_z"])
    c1 = (p["peg_out_x"], p["peg_out_y"], p["peg_out_z"])
    try:
        w0 = section(c0, p["peg_in_w"] / 2, p["peg_in_t"] / 2, 2.3, "XZ")
        w1 = section(c1, p["peg_out_w"] / 2, p["peg_out_t"] / 2, 2.3, "XZ")
        return cq.Workplane("XY").newObject([safe_loft([w0, w1])])
    except Exception:
        return (cq.Workplane("XZ")
                .ellipse(p["peg_out_w"] / 2, p["peg_out_t"] / 2)
                .extrude(abs(c1[1] - c0[1]))
                .translate((c1[0], c0[1], c1[2])))


def build(p):
    parts = {}
    for name, fn in (
        ("body", make_body),
        ("ring", make_ring),
        ("post", make_post),
        ("dome", make_dome),
        ("peg", make_peg),
    ):
        try:
            parts[name] = fn(p)
        except Exception:
            pass
    return parts
