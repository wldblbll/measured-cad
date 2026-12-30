import math
import cadquery as cq

# All dimensions below are in the frame of the film measurements (real object
# about 353 mm long in that frame). build() then recentres everything along X
# and applies one uniform scale so that the finished object is 400 mm long.
PARAMS = {
    "length": 400.0,
    "raw_x_min": -190.0,
    "raw_x_max": 163.0,
    # body (scale factors applied to the section table)
    "body_width_scale": 1.0,
    "body_height_scale": 1.0,
    # ring handle (slightly oval tube)
    "ring_x": -99.0,
    "ring_y": 8.0,
    "ring_z": 179.0,
    "ring_radius": 53.0,
    "ring_tube_radial": 13.2,
    "ring_tube_lateral": 15.8,
    # leaning cone
    "cone_base_x": -56.5,
    "cone_base_y": -7.0,
    "cone_base_z": 128.0,
    "cone_base_r": 31.0,
    "cone_top_x": -80.0,
    "cone_top_y": -3.0,
    "cone_top_z": 235.0,
    "cone_top_r": 18.7,
    # purple side peg
    "peg_x": 27.0,
    "peg_z": 57.0,
    "peg_width": 35.5,
    "peg_height": 34.5,
    "peg_y_start": 35.0,
    "peg_y_end": 121.5,
    # yellow fin
    "fin_root_x": 76.0,
    "fin_root_y": -45.0,
    "fin_root_z": 59.0,
    "fin_root_w": 118.0,
    "fin_root_t": 10.0,
    "fin_tip_x": 75.0,
    "fin_tip_y": -121.5,
    "fin_tip_z": 99.0,
    "fin_tip_w": 48.0,
    "fin_tip_t": 8.0,
}

# x, z_bottom, z_top, y_min/y_max at the bottom, y_min/y_max at the top, exponent
SECTIONS = [
    (-190, 32, 54, -42, 78, -38, 74, 3.4),
    (-186, 22, 72, -58, 95, -53, 90, 3.6),
    (-176, 13, 98, -70, 104, -63, 98, 3.9),
    (-160, 7, 121, -76, 106, -71, 101, 4.0),
    (-142, 4, 143, -77, 102, -71, 97, 4.0),
    (-122, 4, 152, -73, 95, -68, 90, 4.0),
    (-85, 8, 153, -64, 84, -60, 80, 4.0),
    (-50, 14, 151, -61, 80, -56, 74, 3.9),
    (-28, 19, 145, -60, 77, -55, 72, 3.7),
    (-10, 20, 131, -56, 73, -52, 68, 3.5),
    (12, 17, 116, -54, 70, -50, 65, 3.4),
    (32, 9, 121, -60, 75, -56, 71, 3.4),
    (55, 3, 133, -70, 84, -66, 80, 3.4),
    (80, 0, 140, -77, 90, -73, 86, 3.4),
    (103, 1, 133, -76, 88, -71, 84, 3.4),
    (125, 8, 119, -68, 81, -64, 77, 3.3),
    (143, 22, 104, -54, 69, -50, 65, 3.2),
    (156, 40, 88, -34, 51, -32, 49, 3.0),
    (163, 57, 73, -12, 27, -12, 27, 2.8),
]


def _section_wire(p, row, count=24):
    """Closed smooth superelliptic section, in a plane normal to X."""
    x, zb, zt, lb, rb, lt, rt, n = row
    sy = p["body_width_scale"]
    sz = p["body_height_scale"]
    e = 2.0 / n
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
        pts.append(cq.Vector(x, y * sy, z * sz))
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
    centre = cq.Vector(p["ring_x"], p["ring_y"], p["ring_z"])
    try:
        ring = (
            cq.Workplane("XY")
            .moveTo(p["ring_radius"], 0)
            .ellipse(p["ring_tube_radial"], p["ring_tube_lateral"])
            .revolve(360, (0, 0, 0), (0, 1, 0))
            .translate(centre)
        )
        if ring.val().isValid() and abs(ring.val().Volume()) > 1000:
            return ring
    except Exception:
        pass
    solid = cq.Solid.makeTorus(
        p["ring_radius"],
        (p["ring_tube_radial"] + p["ring_tube_lateral"]) / 2.0,
        centre,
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
        .box(
            p["raw_x_max"] - p["raw_x_min"], 160, 146,
            centered=(True, True, False),
        )
        .edges()
        .fillet(45)
        .translate(((p["raw_x_max"] + p["raw_x_min"]) / 2.0, 8, 0))
    )


def _normalise(p, wp):
    """Recentre along X and scale uniformly to the requested length."""
    k = p["length"] / (p["raw_x_max"] - p["raw_x_min"])
    xc = (p["raw_x_max"] + p["raw_x_min"]) / 2.0
    shape = wp.val().translate(cq.Vector(-xc, 0, 0)).scale(k)
    return cq.Workplane("XY").newObject([shape])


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
            parts[name] = _normalise(p, fn(p))
        except Exception:
            if name == "body":
                try:
                    parts[name] = _normalise(p, _fallback_body(p))
                except Exception:
                    pass
    return parts


if __name__ == "__main__":
    result = build(PARAMS)
