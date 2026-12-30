import math
import cadquery as cq

PARAMS = {
    "length": 398.0,
    # body end rounding (built into the loft sections)
    "end_round_front": 16.0,
    "end_round_back": 27.0,
    # red cross bar
    "bar_d": 43.0,
    "bar_len": 267.0,
    "bar_x": 10.0,
    "bar_z": 86.0,
    # green ring
    "ring_x": -92.0,
    "ring_z": 163.5,
    "ring_r": 55.5,
    "ring_tube_r": 12.5,
    "ring_a0": -50.0,
    "ring_a1": 250.0,
    # blue leaning block
    "blue_z0": 85.0,
    "blue_z1": 251.5,
    "blue_x0": 90.5,
    "blue_x1": 118.5,
    "blue_lx0": 66.0,
    "blue_lx1": 49.0,
    "blue_ly0": 64.0,
    "blue_ly1": 50.0,
    "blue_corner": 14.0,
}

# x/half-length, half width, z bottom, z widest, z top, upper exp., lower exp.
SECTIONS = [
    (1.000, 81.0, 4.0, 85.0, 164.0, 5.0, 4.2),
    (0.850, 80.0, 6.0, 90.0, 163.0, 3.1, 2.3),
    (0.740, 73.0, 10.0, 91.0, 155.0, 2.5, 2.0),
    (0.600, 70.0, 19.0, 91.0, 139.0, 2.8, 2.2),
    (0.420, 77.0, 28.0, 88.0, 132.0, 2.7, 2.6),
    (0.210, 91.0, 32.0, 82.0, 132.0, 2.7, 3.5),
    (0.000, 90.5, 33.0, 78.0, 145.0, 2.8, 3.5),
    (-0.100, 90.0, 33.0, 79.0, 156.0, 2.9, 3.1),
    (-0.200, 89.0, 32.0, 79.0, 159.0, 3.0, 2.7),
    (-0.330, 88.0, 30.0, 81.0, 153.0, 3.0, 2.4),
    (-0.520, 80.0, 22.0, 78.0, 128.0, 3.1, 2.3),
    (-0.750, 82.5, 8.0, 68.0, 134.0, 2.7, 2.3),
    (-1.000, 88.0, 3.0, 66.0, 139.0, 2.6, 2.2),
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
    params = [i / float(N_POINTS) for i in range(N_POINTS + 1)]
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

    # stations (x, inset), from +X to -X; each end arc starts on the end
    # face and finishes tangent to the side wall
    angles = [0.0, 25.0, 50.0, 72.0]
    stations = [(half - rf * (1 - math.cos(math.radians(a))),
                 rf * (1 - math.sin(math.radians(a)))) for a in angles]
    # On the end face the section is inset by the full radius; moving
    # inwards the inset shrinks to zero.
    stations = [(half - rf * (1 - math.cos(math.radians(a))),
                 rf * (1 - math.sin(math.radians(a)))) for a in angles]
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
    try:
        a0, a1 = math.radians(p["ring_a0"]), math.radians(p["ring_a1"])
        am = 0.5 * (a0 + a1)

        def pt(a):
            return cq.Vector(cx + r * math.cos(a), 0, cz + r * math.sin(a))

        path = cq.Workplane("XY").newObject(
            [cq.Wire.assembleEdges(
                [cq.Edge.makeThreePointArc(pt(a0), pt(am), pt(a1))])]
        )
        tangent = cq.Vector(-math.sin(a0), 0, math.cos(a0))
        plane = cq.Plane(origin=pt(a0), xDir=cq.Vector(0, 1, 0), normal=tangent)
        ring = cq.Workplane(plane).circle(p["ring_tube_r"]).sweep(path)
        if not ring.val().isValid() or ring.val().Volume() <= 0:
            raise ValueError("invalid ring")
        return ring
    except Exception:
        return cq.Workplane("XY").newObject([
            cq.Solid.makeTorus(r, p["ring_tube_r"],
                               cq.Vector(cx, 0, cz), cq.Vector(0, 1, 0))
        ])


def rounded_rect_wire(cx, z, lx, ly, r):
    return (
        cq.Workplane("XY", origin=(cx, 0, z))
        .rect(lx, ly)
        .extrude(1.0)
        .edges("|Z").fillet(r)
        .faces("<Z").wires().val()
    )


def make_blue(p):
    try:
        r = p["blue_corner"]
        w0 = rounded_rect_wire(p["blue_x0"], p["blue_z0"],
                               p["blue_lx0"], p["blue_ly0"], r * 1.2)
        w1 = rounded_rect_wire(p["blue_x1"], p["blue_z1"],
                               p["blue_lx1"], p["blue_ly1"], r)
        s = as_solid(cq.Solid.makeLoft([w0, w1], True))
        if not s.isValid() or s.Volume() <= 0:
            raise ValueError("invalid block")
        return cq.Workplane("XY").newObject([s])
    except Exception:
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
