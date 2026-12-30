import math
import cadquery as cq

PARAMS = {
    # body (scale factors applied to the section table)
    "length": 400.0,
    "body_width_scale": 1.0,
    "body_height_scale": 1.0,
    "section_exponent": 3.3,
    # ring handle
    "ring_x": -95.0,
    "ring_y": 8.0,
    "ring_z": 185.0,
    "ring_radius": 58.0,
    "ring_tube_radius": 16.5,
    # leaning cone
    "cone_base_x": -45.0,
    "cone_base_y": -4.0,
    "cone_base_z": 128.0,
    "cone_base_r": 35.0,
    "cone_top_x": -80.0,
    "cone_top_y": -3.0,
    "cone_top_z": 250.0,
    "cone_top_r": 19.5,
    # purple side peg
    "peg_x": 50.0,
    "peg_z": 56.0,
    "peg_width": 40.0,
    "peg_height": 39.0,
    "peg_y_start": 35.0,
    "peg_y_end": 121.0,
    # yellow fin
    "fin_root_x": 90.0,
    "fin_root_y": -45.0,
    "fin_root_z": 60.0,
    "fin_root_w": 130.0,
    "fin_root_t": 11.0,
    "fin_tip_x": 91.0,
    "fin_tip_y": -127.0,
    "fin_tip_z": 96.0,
    "fin_tip_w": 52.0,
    "fin_tip_t": 8.0,
}

# x, z_bottom, z_top, y_min/y_max at the bottom, y_min/y_max at the top
SECTIONS = [
    (-200, 41, 56, -40, 68, -38, 65),
    (-198, 33, 62, -53, 83, -50, 79),
    (-193, 23, 70, -65, 97, -61, 90),
    (-182, 11, 83, -73, 105, -63, 90),
    (-165, 3, 103, -76, 108, -61, 83),
    (-147, 0, 125, -76, 107, -58, 74),
    (-128, 2, 142, -74, 103, -56, 69),
    (-105, 6, 148, -72, 100, -56, 68),
    (-70, 13, 150, -68, 92, -56, 67),
    (-35, 20, 148, -61, 80, -54, 64),
    (-12, 23, 140, -55, 69, -50, 57),
    (10, 19, 123, -51, 62, -45, 50),
    (32, 13, 112, -52, 62, -44, 49),
    (55, 7, 120, -59, 70, -49, 58),
    (80, 2, 135, -67, 79, -56, 67),
    (105, 0, 145, -72, 84, -59, 71),
    (130, 1, 142, -74, 86, -61, 72),
    (160, 9, 131, -71, 83, -62, 73),
    (180, 21, 118, -63, 75, -57, 68),
    (193, 38, 103, -47, 59, -43, 55),
    (198, 50, 91, -31, 43, -29, 41),
    (200, 58, 83, -20, 32, -19, 31),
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
