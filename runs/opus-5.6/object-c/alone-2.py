import math
import cadquery as cq

PARAMS = {
    "length": 400.0,
    # body end rounding (built into the loft sections)
    "end_round_front": 18.0,
    "end_round_back": 29.0,
    # red cross bar
    "bar_d": 43.0,
    "bar_len": 262.0,
    "bar_x": 5.0,
    "bar_z": 72.0,
    # green ring (oval tube: wider along Y)
    "ring_x": -94.5,
    "ring_z": 147.0,
    "ring_r": 54.5,
    "ring_tube_r": 10.5,
    "ring_tube_ry": 14.5,
    "ring_a0": -50.0,
    "ring_a1": 235.0,
    # blue leaning block (softly bulged faces)
    "blue_z0": 85.0,
    "blue_z1": 235.0,
    "blue_x0": 87.0,
    "blue_x1": 118.5,
    "blue_lx0": 67.0,
    "blue_lx1": 53.0,
    "blue_ly0": 60.0,
    "blue_ly1": 48.0,
    "blue_exp": 5.0,
    "blue_corner": 12.0,
}

# x/half-length, half width, z bottom, z widest, z top, upper exp., lower exp.
SECTIONS = [
    (1.000, 79.0, 0.0, 76.0, 153.0, 4.4, 4.4),
    (0.920, 78.5, 0.5, 76.0, 152.0, 4.3, 4.3),
    (0.720, 72.5, 9.5, 71.0, 129.0, 3.4, 3.6),
    (0.475, 69.0, 17.0, 66.0, 112.0, 2.6, 3.0),
    (0.240, 80.0, 19.0, 62.0, 110.0, 2.1, 2.8),
    (0.030, 87.0, 19.0, 67.0, 124.0, 2.7, 2.8),
    (-0.150, 88.0, 17.5, 74.0, 139.0, 4.0, 2.7),
    (-0.310, 82.0, 15.0, 71.0, 130.0, 3.3, 2.6),
    (-0.520, 75.0, 13.0, 66.0, 117.0, 2.5, 2.5),
    (-0.720, 82.5, 6.0, 65.0, 123.0, 2.5, 2.3),
    (-0.880, 89.0, 0.5, 64.0, 128.5, 2.5, 2.2),
    (-1.000, 90.0, 0.0, 64.0, 129.0, 2.5, 2.2),
]

N_POINTS = 24     # points per section
N_STATIONS = 23   # stations between the two rounded ends


def pchip(xs, ys, x):
    """Monotone cubic interpolation (no overshoot), xs increasing."""
    n = len(xs)
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    d = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n   # zero slope at both ends
    for i in range(1, n - 1):
        if d[i - 1] * d[i] > 0:
            w1 = 2 * h[i] + h[i - 1]
            w2 = h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    x = min(max(x, xs[0]), xs[-1])
    k = 0
    while k < n - 2 and x > xs[k + 1]:
        k += 1
    t = (x - xs[k]) / h[k]
    return ((2 * t**3 - 3 * t**2 + 1) * ys[k]
            + (t**3 - 2 * t**2 + t) * h[k] * m[k]
            + (-2 * t**3 + 3 * t**2) * ys[k + 1]
            + (t**3 - t**2) * h[k] * m[k + 1])


def section_at(x, half):
    rows = sorted(SECTIONS)
    us = [r[0] for r in rows]
    return [pchip(us, [r[j] for r in rows], x / half) for j in range(1, 7)]


def section_points(x, half, inset):
    w, zb, zm, zt, nu, nl = section_at(x, half)
    w, zb, zt = w - inset, zb + inset, zt - inset
    pts = []
    for i in range(N_POINTS):
        t = 2.0 * math.pi * i / N_POINTS
        c, s = math.cos(t), math.sin(t)
        n = nu if s >= 0 else nl
        r = (abs(c) ** n + abs(s) ** n) ** (-1.0 / n)
        h = (zt - zm) if s >= 0 else (zm - zb)
        pts.append((x, w * r * c, zm + h * r * s))
    return pts


def section_wire(pts):
    # identical parameters everywhere => shared knots => light surface
    n = len(pts)
    params = [i / float(n) for i in range(n + 1)]
    edge = cq.Edge.makeSpline(
        [cq.Vector(*q) for q in pts], periodic=True, parameters=params)
    return cq.Wire.assembleEdges([edge])


def polygon_area(pts):
    a = 0.0
    for i in range(len(pts)):
        _, y0, z0 = pts[i]
        _, y1, z1 = pts[(i + 1) % len(pts)]
        a += y0 * z1 - y1 * z0
    return abs(a) / 2.0


def as_solid(shape):
    sol = shape.Solids()
    return sol[0] if sol else shape


def make_body(p):
    half = p["length"] / 2.0
    rf, rb = p["end_round_front"], p["end_round_back"]

    stations = []   # (x, inset), from +X to -X
    angles = [0.0, 25.0, 50.0, 72.0]
    for a in angles:
        t = math.radians(a)
        stations.append((half - rf * (1 - math.cos(t)),
                         rf * (1 - math.sin(t))))
    # NOTE: replaced just below by the correct quarter-round stations
    stations = []
    for a in angles:
        t = math.radians(a)
        stations.append((half - rf * (1 - math.cos(t)),
                         rf * (1 - math.sin(t))))
    xa, xb = half - rf, -half + rb
    for i in range(N_STATIONS):
        stations.append((xa + (xb - xa) * i / (N_STATIONS - 1), 0.0))
    for a in reversed(angles):
        t = math.radians(a)
        stations.append((-half + rb * (1 - math.cos(t)),
                         rb * (1 - math.sin(t))))

    sections = [section_points(x, half, ins) for x, ins in stations]
    wires = [section_wire(s) for s in sections]

    # expected volume, used to reject a bad smooth loft
    areas = [polygon_area(s) for s in sections]
    expected = sum(
        0.5 * (areas[i] + areas[i + 1]) * (stations[i][0] - stations[i + 1][0])
        for i in range(len(stations) - 1))

    try:
        solid = as_solid(cq.Solid.makeLoft(wires, False))
        if not solid.isValid():
            raise ValueError("invalid smooth loft")
        if abs(solid.Volume() / expected - 1.0) > 0.08:
            raise ValueError("unexpected loft volume")
    except Exception:
        solid = as_solid(cq.Solid.makeLoft(wires, True))
    return cq.Workplane("XY").newObject([solid])


def make_bar(p):
    return (
        cq.Workplane("XZ", origin=(p["bar_x"], 0, p["bar_z"]))
        .circle(p["bar_d"] / 2.0)
        .extrude(p["bar_len"] / 2.0, both=True)
    )


def make_ring(p):
    cx, cz, r = p["ring_x"], p["ring_z"], p["ring_r"]
    a0, a1 = math.radians(p["ring_a0"]), math.radians(p["ring_a1"])
    am = 0.5 * (a0 + a1)

    def pt(a):
        return cq.Vector(cx + r * math.cos(a), 0, cz + r * math.sin(a))

    def sweep_ring(oval):
        path = cq.Workplane("XY").newObject(
            [cq.Wire.assembleEdges(
                [cq.Edge.makeThreePointArc(pt(a0), pt(am), pt(a1))])]
        )
        tangent = cq.Vector(-math.sin(a0), 0, math.cos(a0))
        plane = cq.Plane(origin=pt(a0), xDir=cq.Vector(0, 1, 0),
                         normal=tangent)
        wp = cq.Workplane(plane)
        if oval:
            wp = wp.ellipse(p["ring_tube_ry"], p["ring_tube_r"])
        else:
            wp = wp.circle(0.5 * (p["ring_tube_r"] + p["ring_tube_ry"]))
        ring = wp.sweep(path)
        if not ring.val().isValid() or ring.val().Volume() <= 0:
            raise ValueError("invalid ring")
        return ring

    for oval in (True, False):
        try:
            return sweep_ring(oval)
        except Exception:
            pass
    return cq.Workplane("XY").newObject([
        cq.Solid.makeTorus(r, 0.5 * (p["ring_tube_r"] + p["ring_tube_ry"]),
                           cq.Vector(cx, 0, cz), cq.Vector(0, 1, 0))
    ])


def soft_rect_wire(cx, z, lx, ly, n, count=32):
    """Superellipse: rectangle with soft corners and slightly bulged sides."""
    pts = []
    for i in range(count):
        t = 2.0 * math.pi * i / count
        c, s = math.cos(t), math.sin(t)
        r = (abs(c) ** n + abs(s) ** n) ** (-1.0 / n)
        pts.append((cx + 0.5 * lx * r * c, 0.5 * ly * r * s, z))
    return section_wire(pts)


def rounded_rect_wire(cx, z, lx, ly, r):
    return (
        cq.Workplane("XY", origin=(cx, 0, z))
        .rect(lx, ly)
        .extrude(1.0)
        .edges("|Z").fillet(r)
        .faces("<Z").wires().val()
    )


def make_blue(p):
    bottom = (p["blue_x0"], p["blue_z0"], p["blue_lx0"], p["blue_ly0"])
    top = (p["blue_x1"], p["blue_z1"], p["blue_lx1"], p["blue_ly1"])
    expected = (0.5 * (bottom[2] * bottom[3] + top[2] * top[3])
                * (top[1] - bottom[1]))

    def soft():
        n = p["blue_exp"]
        return [soft_rect_wire(*bottom, n), soft_rect_wire(*top, n)]

    def rounded():
        r = p["blue_corner"]
        return [rounded_rect_wire(*bottom, r * 1.2),
                rounded_rect_wire(*top, r)]

    for wires in (soft, rounded):
        try:
            s = as_solid(cq.Solid.makeLoft(wires(), True))
            if not s.isValid() or not 0.8 < s.Volume() / expected < 1.1:
                raise ValueError("invalid block")
            return cq.Workplane("XY").newObject([s])
        except Exception:
            pass
    return (
        cq.Workplane("XY", origin=(p["blue_x0"], 0, p["blue_z0"]))
        .rect(p["blue_lx0"], p["blue_ly0"])
        .workplane(offset=p["blue_z1"] - p["blue_z0"])
        .center(p["blue_x1"] - p["blue_x0"], 0)
        .rect(p["blue_lx1"], p["blue_ly1"])
        .loft(ruled=True, combine=True)
    )


def build(p):
    parts = {}
    for name, fn in (
        ("body", make_body),
        ("cross_bar", make_bar),
        ("ring_handle", make_ring),
        ("blue_block", make_blue),
    ):
        try:
            parts[name] = fn(p)
        except Exception as exc:
            print("part failed:", name, exc)
    return parts


if __name__ == "__main__":
    result = build(PARAMS)
