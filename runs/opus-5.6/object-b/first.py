import math
import cadquery as cq

PARAMS = {
    # body (scale factors applied to the section table)
    "length": 400.0,
    "body_width_scale": 1.0,
    "body_height_scale": 1.0,
    "section_exponent": 3.3,
    # ring handle
    "ring_x": -102.0,
    "ring_y": 8.0,
    "ring_z": 177.0,
    "ring_radius": 58.5,
    "ring_tube_radius": 16.5,
    # leaning cone
    "cone_base_x": -53.0,
    "cone_base_y": -4.0,
    "cone_base_z": 128.0,
    "cone_base_r": 34.5,
    "cone_top_x": -84.0,
    "cone_top_y": -3.0,
    "cone_top_z": 243.0,
    "cone_top_r": 19.0,
    # purple side peg
    "peg_x": 47.0,
    "peg_z": 56.0,
    "peg_width": 40.0,
    "peg_height": 36.0,
    "peg_y_start": 35.0,
    "peg_y_end": 123.0,
    # yellow fin
    "fin_root_x": 82.0,
    "fin_root_y": -45.0,
    "fin_root_z": 61.0,
    "fin_root_w": 106.0,
    "fin_root_t": 10.0,
    "fin_tip_x": 84.0,
    "fin_tip_y": -127.0,
    "fin_tip_z": 92.0,
    "fin_tip_w": 49.0,
    "fin_tip_t": 8.0,
}

# x, z_bottom, z_top, y_min/y_max at the bottom, y_min/y_max at the top
SECTIONS = [
    (-200, 36, 50, -45, 72, -42, 68),
    (-196, 22, 62, -58, 90, -54, 82),
    (-185, 10, 84, -70, 103, -60, 86),
    (-165, 2, 115, -76, 108, -58, 78),
    (-145, 0, 138, -75, 106, -57, 70),
    (-125, 2, 147, -74, 103, -56, 68),
    (-80, 9, 149, -70, 96, -56, 68),
    (-35, 19, 146, -60, 80, -54, 64),
    (-10, 23, 130, -53, 66, -50, 56),
    (20, 18, 114, -50, 62, -46, 52),
    (50, 8, 125, -58, 70, -50, 60),
    (80, 1, 145, -66, 78, -56, 68),
    (100, 0, 150, -70, 83, -58, 70),
    (130, 1, 145, -74, 86, -61, 72),
    (160, 9, 130, -70, 82, -60, 70),
    (180, 22, 114, -60, 72, -54, 63),
    (193, 42, 95, -42, 54, -38, 48),
    (200, 62, 78, -16, 28, -16, 28),
]


def _section_wire(p, row, count=24):
    """Closed smooth superelliptic section, in a plane normal to X."""
    x, zb, zt, lb, rb, lt, rt = row
    sx = p["length"] / 400.0
    sy = p["body_width_scale"]
    sz = p["body_height_scale"]
    e = 2.0 / p["section_exponent"]
    pts = []
    for i in range(count):
        a = 2.0 * math.pi * (i + 0.5) / count
        c, s = math.cos(a), math.sin(a)
        u = math.copysign(abs(c) ** e, c)
        v = math.copysign(abs(s) ** e, s)
        t = (v + 1.0) / 2.0
        left = lb + (lt - lb) * t
        right = rb + (rt - rb) * t
        y = (left + right) / 2.0 + u * (right - left) / 2.0
        z = zb + (zt - zb) * t
        pts.append(cq.Vector(x * sx, y * sy, z * sz))
    edge = cq.Edge.makeSpline(pts, periodic=True)
    return cq.Wire.assembleEdges([edge])


def _body(p):
    wires = [_section_wire(p, r) for r in SECTIONS]
    try:
        solid = cq.Solid.makeLoft(wires, False)
        if solid.isValid() and abs(solid.Volume()) > 1000:
            return cq.Workplane("XY").newObject([solid])
    except Exception:
        pass
    solid = cq.Solid.makeLoft(wires, True)
    return cq.Workplane("XY").newObject([solid])


def _ring(p):
    solid = cq.Solid.makeTorus(
        p["ring_radius"],
        p["ring_tube_radius"],
        cq.Vector(p["ring_x"], p["ring_y"], p["ring_z"]),
        cq.Vector(0, 1, 0),
    )
    return cq.Workplane("XY").newObject([solid])


def _cone(p):
    up = cq.Vector(0, 0, 1)
    base = cq.Wire.makeCircle(
        p["cone_base_r"],
        cq.Vector(p["cone_base_x"], p["cone_base_y"], p["cone_base_z"]),
        up,
    )
    top = cq.Wire.makeCircle(
        p["cone_top_r"],
        cq.Vector(p["cone_top_x"], p["cone_top_y"], p["cone_top_z"]),
        up,
    )
    return cq.Workplane("XY").newObject([cq.Solid.makeLoft([base, top], True)])


def _peg(p):
    # The XZ normal is -Y, so a negative extrusion goes towards +Y
    peg = (
        cq.Workplane("XZ", origin=(p["peg_x"], p["peg_y_start"], p["peg_z"]))
        .ellipse(p["peg_width"] / 2.0, p["peg_height"] / 2.0)
        .extrude(-(p["peg_y_end"] - p["peg_y_start"]))
    )
    try:
        softened = peg.faces(">Y").edges().fillet(0.8)
        if softened.val().isValid():
            return softened
    except Exception:
        pass
    return peg


def _fin(p):
    def ellipse_wire(prefix):
        return (
            cq.Workplane(
                "XZ",
                origin=(p[prefix + "_x"], p[prefix + "_y"], p[prefix + "_z"]),
            )
            .ellipse(p[prefix + "_w"] / 2.0, p[prefix + "_t"] / 2.0)
            .wires()
            .val()
        )

    solid = cq.Solid.makeLoft(
        [ellipse_wire("fin_root"), ellipse_wire("fin_tip")], True
    )
    return cq.Workplane("XY").newObject([solid])


def _fallback_body(p):
    return (
        cq.Workplane("XY")
        .box(p["length"], 160, 146, centered=(True, True, False))
        .edges()
        .fillet(45)
    )


def build(p):
    parts = {}
    builders = (
        ("body", _body),
        ("ring_handle", _ring),
        ("cone", _cone),
        ("side_peg", _peg),
        ("fin", _fin),
    )
    for name, fn in builders:
        try:
            parts[name] = fn(p)
        except Exception:
            if name == "body":
                try:
                    parts[name] = _fallback_body(p)
                except Exception:
                    pass
    return parts


if __name__ == "__main__":
    result = build(PARAMS)
