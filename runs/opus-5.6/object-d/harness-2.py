import math
import cadquery as cq

PARAMS = {
    "length": 400.0,
    # ring (elliptical tube: thinner radially than along Y)
    "ring_x": 91.5, "ring_y": 6.0, "ring_z": 195.5,
    "ring_R": 60.0, "ring_r_rad": 12.7, "ring_r_y": 15.3,
    # white post (leans towards the rear at its base)
    "post_top_x": -17.0, "post_top_y": -5.0, "post_top_z": 196.5,
    "post_top_dx": 52.0, "post_top_dy": 53.0,
    "post_bot_x": -38.0, "post_bot_y": -5.0, "post_bot_z": 80.0,
    "post_bot_dx": 61.0, "post_bot_dy": 54.0,
    # red dome (ellipsoid with a flat base)
    "dome_x": -111.5, "dome_y": 17.0, "dome_z": 141.0,
    "dome_rx": 40.0, "dome_ry": 39.5, "dome_rz": 48.5,
    "dome_base_z": 125.0,
    # yellow peg (points to -Y)
    "peg_in_x": 33.0, "peg_in_y": -45.0, "peg_in_z": 83.0,
    "peg_in_w": 70.0, "peg_in_t": 21.0,
    "peg_out_x": 20.5, "peg_out_y": -109.0, "peg_out_z": 70.5,
    "peg_out_w": 32.0, "peg_out_t": 9.0,
}

# body stations: x, y centre, z bottom, z top, half width, superellipse exponent
STATIONS = [
    (-200.0, 11.0, 58.0, 142.0, 49.0, 3.0),
    (-196.0, 10.0, 39.0, 156.0, 62.0, 3.3),
    (-187.0, 7.0, 20.0, 168.0, 75.0, 3.6),
    (-170.0, 1.0, 7.0, 176.0, 88.0, 3.8),
    (-150.0, -7.0, 2.0, 177.0, 97.0, 3.8),
    (-130.0, -11.0, 1.0, 171.0, 100.0, 3.5),
    (-110.0, -13.0, 7.0, 157.0, 96.0, 3.2),
    (-88.0, -13.0, 20.0, 137.0, 78.0, 2.9),
    (-62.0, -13.0, 35.0, 118.0, 57.0, 2.7),
    (-36.0, -13.0, 41.0, 110.0, 49.0, 2.7),
    (-10.0, -12.0, 34.0, 117.0, 54.0, 2.7),
    (20.0, -9.0, 23.0, 135.0, 67.0, 2.9),
    (50.0, -5.0, 19.0, 152.0, 77.0, 3.1),
    (80.0, -4.0, 21.0, 165.0, 82.0, 3.2),
    (106.0, -3.0, 26.0, 170.0, 84.0, 3.4),
    (130.0, 0.0, 31.0, 165.0, 83.0, 3.5),
    (152.0, 4.0, 36.0, 152.0, 77.0, 3.4),
    (172.0, 9.0, 44.0, 133.0, 66.0, 3.2),
    (187.0, 13.0, 53.0, 115.0, 51.0, 3.0),
    (196.0, 15.0, 64.0, 103.0, 37.0, 2.8),
    (199.0, 16.0, 72.0, 95.0, 26.0, 2.6),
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
            section((x * k, yc, (zb + zt) / 2.0), hw, (zt - zb) / 2.0, n, "YZ")
            for x, yc, zb, zt, hw, n in STATIONS
        ]
        return cq.Workplane("XY").newObject([safe_loft(wires)])
    except Exception:
        rear = (cq.Workplane("XY").box(90, 194, 172)
                .edges().fillet(30).translate((-153 * k, -7, 88)))
        front = (cq.Workplane("XY").box(160, 168, 138)
                 .edges().fillet(35).translate((115 * k, -1, 97)))
        waist = (cq.Workplane("YZ").ellipse(48, 34).extrude(220)
                 .translate((-140, -11, 76)))
        return rear.union(waist).union(front)


def make_ring(p):
    R = p["ring_R"]
    try:
        # elliptical section revolved around the Y axis
        ring = (cq.Workplane("XY").center(R, 0)
                .ellipse(p["ring_r_rad"], p["ring_r_y"])
                .revolve(360, (-R, 0, 0), (-R, 1, 0))
                .translate((p["ring_x"], p["ring_y"], p["ring_z"])))
        s = ring.val()
        if not s.isValid() or s.Volume() <= 0:
            raise ValueError("bad ring")
        return ring
    except Exception:
        t = cq.Solid.makeTorus(
            R, (p["ring_r_rad"] + p["ring_r_y"]) / 2.0,
            cq.Vector(p["ring_x"], p["ring_y"], p["ring_z"]),
            cq.Vector(0, 1, 0))
        return cq.Workplane("XY").newObject([t])


def make_post(p):
    c0 = (p["post_bot_x"], p["post_bot_y"], p["post_bot_z"])
    c1 = (p["post_top_x"], p["post_top_y"], p["post_top_z"])
    try:
        w0 = section(c0, p["post_bot_dx"] / 2, p["post_bot_dy"] / 2, 2.8, "XY")
        w1 = section(c1, p["post_top_dx"] / 2, p["post_top_dy"] / 2, 2.8, "XY")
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
        dome = cq.Workplane("XY").newObject([s])
    except Exception:
        r = (p["dome_rx"] + p["dome_ry"] + p["dome_rz"]) / 3.0
        dome = cq.Workplane("XY").sphere(r).translate(pos.toTuple())
    # flat base
    try:
        h = 200.0
        cutter = (cq.Workplane("XY").box(300, 300, h)
                  .translate((pos.x, pos.y, p["dome_base_z"] - h / 2.0)))
        c = dome.cut(cutter)
        solids = c.solids().vals()
        if len(solids) == 1 and solids[0].isValid() and solids[0].Volume() > 1000.0:
            return cq.Workplane("XY").newObject([solids[0]])
    except Exception:
        pass
    return dome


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
