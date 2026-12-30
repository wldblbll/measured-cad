"""What the model is shown: its own work on the photos, a sheet of views, and a table of measured errors."""
import colorsys

import cv2
import numpy as np
import trimesh
from scipy.spatial import cKDTree

from .cad import merge
from .scene import VIEWS, raycaster, sample

REAL, MODEL, PART = (60, 210, 60), (40, 40, 240), (60, 235, 255)  # green, red, yellow, in OpenCV's BGR order


def label(images):
    return [
        cv2.putText(image.copy(), f"view {i}", (12, 40), 0, 1.1, (0, 0, 255), 3, cv2.LINE_AA)
        for i, image in enumerate(images, 1)
    ]


def overlay(scene, parts, transform, view, width=1000):
    """The photo with the real outline, the outline of the model and the limits between its parts."""
    seen, real = scene.seen_parts(parts, transform, view), scene.masks[view]
    image = (scene.photos[view] * 0.8 + 40).astype(np.uint8)
    limits = np.zeros(seen.shape, bool)
    limits[:, 1:] |= seen[:, 1:] != seen[:, :-1]
    limits[1:] |= seen[1:] != seen[:-1]
    image[limits & (seen >= 0)] = PART
    for mask, colour in ((real, REAL), (seen >= 0, MODEL)):
        lines = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]
        cv2.drawContours(image, lines, -1, colour, 2, cv2.LINE_AA)
    y, x = np.nonzero(real | (seen >= 0))
    margin = 24
    image = image[max(y.min() - margin, 0) : y.max() + margin, max(x.min() - margin, 0) : x.max() + margin]
    return cv2.resize(image, (width, round(image.shape[0] * width / image.shape[1])), interpolation=cv2.INTER_AREA)


def overlays(scene, parts, transform):
    return label([overlay(scene, parts, transform, view) for view in VIEWS])


def sheet(parts, width=640, height=400):
    """Six views of the model alone, one colour per part."""
    mesh, part_of_face = merge(parts)
    palette = np.array([colorsys.hsv_to_rgb(i * 0.618 % 1, 0.45, 0.95) for i in range(len(parts))])
    ray, centre, size = raycaster(mesh), mesh.bounds.mean(0), np.linalg.norm(mesh.extents)
    angles = (
        ("front left", 40, 15), ("left", 90, 3), ("rear left", 140, 15),
        ("front", 0, 5), ("rear", 180, 5), ("top", 90, 80),
    )  # fmt: skip
    tiles = []
    for name, azimuth, elevation in angles:
        a, e = np.radians([azimuth, elevation])
        toward = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])
        right = np.cross([0, 0, 1], toward)
        right /= np.linalg.norm(right)
        up = np.cross(toward, right)
        pixel = size * 1.02 / width
        x, y = np.meshgrid((np.arange(width) - width / 2) * pixel, (height / 2 - np.arange(height)) * pixel)
        origins = centre + toward * size * 2 + x.ravel()[:, None] * right + y.ravel()[:, None] * up
        hit = ray.intersects_first(origins, np.tile(-toward, (len(origins), 1)))
        colours, seen = np.ones((width * height, 3)), hit >= 0
        light = np.abs(mesh.face_normals[hit[seen]] @ (toward * 0.7 + up * 0.6 + right * 0.3) / 0.97)
        colours[seen] = palette[part_of_face[hit[seen]]] * (0.35 + 0.65 * light).clip(0, 1)[:, None]
        tile = (colours.reshape(height, width, 3)[:, :, ::-1] * 255).astype(np.uint8).copy()
        tiles.append(cv2.putText(tile, name, (8, 24), 0, 0.7, (0, 0, 0), 2))
    return np.vstack([np.hstack(tiles[:3]), np.hstack(tiles[3:])])


def measurements(scene, parts, transform):
    """Text table, in the axes and millimetres of the model: overall size, 19 sections, then an offset for each part."""
    back = np.linalg.inv(transform)
    real_mesh = scene.measured.copy()
    real_mesh.apply_transform(back)
    model_mesh = merge(parts)[0]
    real, model = (sample(mesh, 400000)[0] for mesh in (real_mesh, model_mesh))
    bounds = trimesh.transform_points(scene.bounds.T, back)
    length, top, ground = np.ptp(bounds[:, 0]), bounds[1, 2], model_mesh.bounds[0, 2]
    height, slab = top - ground, 0.007 * length

    def at(values, percent):
        return f"{np.percentile(values, percent):.0f}" if len(values) > 12 else "-"

    sizes = []
    for i, axis in enumerate("XYZ"):
        doubt = "" if scene.trusted[i] else " (UNCERTAIN, rely on the photos)"
        mine = model_mesh.bounds[:, i]
        sizes.append(f"{axis} {bounds[0, i]:.0f} to {bounds[1, i]:.0f}{doubt} / {mine[0]:.0f} to {mine[1]:.0f}")
    levels = [ground + q * height for q in (0.2, 0.4, 0.6)]
    lines = [
        "Measured extent / yours: " + "; ".join(sizes) + ".",
        "Sections: for each X, the highest point, then the extent in Y at three heights. Each cell: measured / yours.",
        "X | Z of the top | " + " | ".join(f"Y at Z={z:.0f}" for z in levels),
    ]
    for x in np.linspace(bounds[0, 0] + 0.02 * length, bounds[1, 0] - 0.02 * length, 19):
        a, b = (points[np.abs(points[:, 0] - x) < slab] for points in (real, model))
        cells = [f"{at(a[:, 2], 99.7)} / {at(b[:, 2], 99.7)}"]
        for z in levels:
            a1, b1 = (points[np.abs(points[:, 2] - z) < slab][:, 1] for points in (a, b))
            cells.append(f"{at(a1, 2)} to {at(a1, 98)} / {at(b1, 2)} to {at(b1, 98)}")
        lines.append(f"{x:.0f} | " + " | ".join(cells))

    lines.append("Average move that would bring each part closer to the real surface:")
    tree, ray = cKDTree(real), raycaster(model_mesh)
    for name, (vertices, faces) in parts.items():
        mesh = trimesh.Trimesh(vertices, faces, process=False)
        points, face = sample(mesh, 2500)
        normals = mesh.face_normals[face]
        outside = ~ray.intersects_any(points + normals * 0.003 * length, normals)
        outside &= points[:, 2] > ground + 0.06 * height
        if outside.sum() < 60:
            continue
        distance, nearest = tree.query(points[outside])
        dx, dy, dz = np.median(real[nearest] - points[outside], axis=0)
        lines.append(
            f"- {name}: dX {dx:+.0f}, dY {dy:+.0f}, dZ {dz:+.0f} "
            f"(median distance to the real surface {np.median(distance):.0f})"
        )
    return "\n".join(lines)
