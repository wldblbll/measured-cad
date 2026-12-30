"""Build an object folder from your own photos. No language model here, only geometry.

You bring: photos of an object standing on the ground, taken all around it; the cameras found by COLMAP; one mask per
photo. The surface is the visual hull: the largest shape that fits inside every outline. It is simple and has no network
to install, but it cannot see hollows. A better surface (photogrammetry, a scan) can replace it in `measured.npz`.
"""
import json
from pathlib import Path

import cv2
import numpy as np
import trimesh
from scipy.ndimage import gaussian_filter, map_coordinates
from skimage.measure import marching_cubes

GRID = 180  # voxels along the longest side
TOLERATED = 1  # outlines allowed to be wrong at any given place


def load_views(colmap, images, masks):
    """Undistorted photos and masks, with their cameras, and the 3D points followed by COLMAP."""
    import pycolmap

    model = pycolmap.Reconstruction(str(colmap))
    views = []
    for image in sorted(model.images.values(), key=lambda i: i.name):
        if not image.has_pose:
            continue
        photo = cv2.imread(str(Path(images) / image.name))
        mask = cv2.imread(str((Path(masks) / image.name).with_suffix(".png")), cv2.IMREAD_GRAYSCALE)
        if photo is None or mask is None:
            raise FileNotFoundError(f"photo or mask missing for {image.name}")
        camera = model.cameras[image.camera_id]
        height, width = photo.shape[:2]
        focal, centre = float(camera.mean_focal_length()), np.array([width, height]) / 2
        x, y = np.meshgrid(np.arange(width) + 0.5, np.arange(height) + 0.5)
        rays = np.c_[(np.c_[x.ravel(), y.ravel()] - centre) / focal, np.ones(width * height)]
        source = (np.asarray(camera.img_from_cam(rays)) - 0.5).reshape(height, width, 2).astype(np.float32)
        pose = image.cam_from_world() if callable(image.cam_from_world) else image.cam_from_world
        matrix = np.asarray(pose.matrix())
        views.append({
            "photo": cv2.remap(photo, source, None, cv2.INTER_LINEAR),
            "mask": cv2.remap(mask, source, None, cv2.INTER_LINEAR) > 127,
            "R": matrix[:, :3], "t": matrix[:, 3], "f": focal, "c": centre,
        })  # fmt: skip
    points = np.array([p.xyz for p in model.points3D.values() if p.error < 1.5 and p.track.length() >= 3])
    return views, points


def find_ground(points, centers):
    """The plane that carries the most points, facing the cameras. Returns (normal, point of the plane)."""
    rough_up = np.linalg.svd(centers - centers.mean(0))[2][2]
    rough_up *= np.sign(rough_up @ (centers.mean(0) - np.median(points, 0)))
    size = np.linalg.norm(np.percentile(points, 95, 0) - np.percentile(points, 5, 0))
    rng, best = np.random.default_rng(0), (0, None)
    for _ in range(3000):
        a, b, c = points[rng.choice(len(points), 3, False)]
        normal = np.cross(b - a, c - a)
        if np.linalg.norm(normal) < 1e-12:
            continue
        normal /= np.linalg.norm(normal) * np.sign(normal @ rough_up or 1)
        if normal @ rough_up < 0.8:
            continue
        count = (np.abs((points - a) @ normal) < 0.002 * size).sum()
        if count > best[0]:
            best = (count, (normal, a))
    if best[1] is None:
        raise ValueError("no ground found: the object must stand on a textured, flat surface")
    normal, a = best[1]
    for _ in range(5):
        on = points[np.abs((points - a) @ normal) < 0.002 * size]
        a = on.mean(0)
        better = np.linalg.svd(on - a, full_matrices=False)[2][2]
        normal = better * np.sign(better @ normal)
    return normal, a


def visual_hull(views, middle, radius, axes):
    """Carve a grid with every outline. Returns a mesh in the axes given, centred on `middle`."""
    low, high = np.array([-radius, -radius, 0.0]), np.array([radius, radius, 1.6 * radius])
    for passes in range(2):  # a coarse pass finds the object, a fine one draws it
        step = (high - low).max() / (60 if passes == 0 else GRID)
        shape = np.ceil((high - low) / step).astype(int) + 1
        grid = np.stack(np.meshgrid(*[low[a] + np.arange(shape[a]) * step for a in range(3)], indexing="ij"), -1)
        world = grid.reshape(-1, 3) @ axes + middle
        worst = np.full((TOLERATED + 1, len(world)), -1e9, np.float32)
        votes = np.zeros(len(world), int)
        for view in views:
            mask = view["mask"].astype(np.uint8)
            outside = cv2.distanceTransform(1 - mask, cv2.DIST_L2, 5) - cv2.distanceTransform(mask, cv2.DIST_L2, 5)
            local = world @ view["R"].T + view["t"]
            depth = np.maximum(local[:, 2], 1e-6)
            pixel = local[:, :2] / depth[:, None] * view["f"] + view["c"]
            height, width = mask.shape
            inside = (pixel > 1).all(1) & (pixel[:, 0] < width - 2) & (pixel[:, 1] < height - 2) & (local[:, 2] > 0)
            votes += inside
            value = np.full(len(world), -1e9, np.float32)
            where = [pixel[inside, 1] - 0.5, pixel[inside, 0] - 0.5]
            value[inside] = map_coordinates(outside, where, order=1) * depth[inside] / view["f"]
            worst = np.sort(np.vstack([worst, value[None]]), axis=0)[1:]
        worst[0][votes < len(views) / 2] = step  # a place that few photos show is not the object
        field = np.clip(worst[0].reshape(shape), -9 * step, 9 * step)
        full = np.argwhere(field < 0)
        if not len(full):
            raise ValueError("the outlines have nothing in common: check the masks (object in white) and the cameras")
        if passes == 0:
            low, high = low + (full.min(0) - 2) * step, low + (full.max(0) + 2) * step
            low[2] = 0.0
    field = np.pad(gaussian_filter(field, 0.6), 1, constant_values=step)
    vertices, faces, _, _ = marching_cubes(field, 0)
    mesh = trimesh.Trimesh(vertices * step + low - step, faces)
    if mesh.volume < 0:
        mesh.invert()
    return max(mesh.split(only_watertight=False), key=lambda part: part.area)


def prepare(colmap, masks, images, out, name="My object", length=400.0):
    views, points = load_views(colmap, images, masks)
    centers = np.array([-view["R"].T @ view["t"] for view in views])
    normal, ground = find_ground(points, centers)
    # the point the cameras look at, brought down to the ground
    directions = np.array([view["R"][2] for view in views])
    blocks = np.eye(3) - np.einsum("ni,nj->nij", directions, directions)
    target = np.linalg.solve(blocks.sum(0), np.einsum("nij,nj->i", blocks, centers))
    middle = target - ((target - ground) @ normal) * normal
    x = centers[0] - middle
    x -= (x @ normal) * normal
    x /= np.linalg.norm(x)
    radius = 0.8 * np.median(np.linalg.norm(centers - middle, axis=1))
    axes = np.array([x, np.cross(normal, x), normal])
    mesh = visual_hull(views, middle, radius, axes)

    # X along the long side of the object, seen from above, on the side of the first photo
    (_, (w, h), degrees) = cv2.minAreaRect((mesh.vertices[:, :2] / radius * 1000).astype(np.float32))
    turn = np.radians(degrees if w >= h else degrees + 90)
    turn += np.pi if np.cos(turn) < 0 else 0
    rotation = np.array([[np.cos(turn), np.sin(turn), 0], [-np.sin(turn), np.cos(turn), 0], [0, 0, 1]])
    mesh.vertices = mesh.vertices @ rotation.T
    axes = rotation @ axes
    low, high = mesh.bounds
    shift = np.array([(low[0] + high[0]) / 2, (low[1] + high[1]) / 2, 0])
    scale = length / (high[0] - low[0])
    mesh.vertices = (mesh.vertices - shift) * scale
    middle = middle + shift @ axes

    around = (centers - middle) @ axes.T
    angles = np.arctan2(around[:, 1], around[:, 0])
    chosen = [int(np.argmin(np.abs(np.angle(np.exp(1j * (angles - k * np.pi / 4)))))) for k in range(8)]
    if len(set(chosen)) < 8:
        raise ValueError("the photos do not go all the way around the object: 8 different directions are needed")
    out = Path(out)
    for folder in ("photos", "masks"):
        (out / folder).mkdir(parents=True, exist_ok=True)
    for i, k in enumerate(chosen, 1):
        cv2.imwrite(str(out / f"photos/view-{i}.jpg"), views[k]["photo"], [cv2.IMWRITE_JPEG_QUALITY, 92])
        cv2.imwrite(str(out / f"masks/view-{i}.png"), views[k]["mask"].astype(np.uint8) * 255)
    bounds = mesh.bounds.T.copy()
    bounds[2, 0] = 0.0
    np.savez_compressed(
        out / "measured.npz",
        R=np.array([views[k]["R"] @ axes.T for k in chosen]),
        t=np.array([scale * (views[k]["R"] @ middle + views[k]["t"]) for k in chosen]),
        f=np.array([views[k]["f"] for k in chosen]),
        c=np.array([views[k]["c"] for k in chosen]),
        vertices=mesh.vertices.astype(np.float32),
        faces=mesh.faces.astype(np.int32),
        bounds=bounds,
        trusted=np.ones(3, bool),
    )
    info = {"name": name, "measured_from": f"visual hull of {len(views)} outlines"}
    (out / "object.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    size = np.ptp(bounds, axis=1)
    print(f"{out}: {size[0]:.0f} x {size[1]:.0f} x {size[2]:.0f} mm if the length is {length:.0f} mm")
