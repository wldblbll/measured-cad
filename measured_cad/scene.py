"""One photographed object: 8 photos, their cameras, the real outlines and the measured surface.

Everything is in the object's axes: Z up, ground at 0, X along the length, about 400 mm long.
A camera maps a point X to the pixel `(R X + t)[:2] / (R X + t)[2] * f + c`.
"""
import json
from pathlib import Path

import cv2
import numpy as np
import trimesh
from scipy.spatial import cKDTree

from .cad import merge

VIEWS = range(8)


def raycaster(mesh):
    return trimesh.ray.ray_pyembree.RayMeshIntersector(mesh, scale_to_box=False)


def sample(mesh, count, seed=0):
    return trimesh.sample.sample_surface(mesh, count, seed=seed)


def sample_above_ground(mesh, count=30000, margin=0.05):
    """Points on the surface, without the lowest 5 %, which cameras rarely see."""
    points = sample(mesh, count)[0]
    return points[points[:, 2] > margin * points[:, 2].max()]


def rest_on_ground(mesh):
    mesh.vertices = mesh.vertices - [0, 0, mesh.vertices[:, 2].min()]
    return mesh


def align_on_ground(model, target, steps=90):
    """Best 4x4 transform from model points to target points, both standing on Z = 0.

    Only a turn on the ground, a slide on the ground and one single scale are allowed: wrong proportions stay wrong.
    """
    def extent(points, axis):
        return np.percentile(points[:, axis], [0.5, 99.5])

    scale = np.ptp(extent(target, 0)) / np.ptp(extent(model, 0))
    angle = 0.0
    slide = np.array([extent(target, a).mean() - scale * extent(model, a).mean() for a in (0, 1)])
    target_tree = cKDTree(target)
    transform = np.eye(4)
    for _ in range(steps):
        cos, sin = np.cos(angle), np.sin(angle)
        transform = np.eye(4)
        transform[:2, :2] = scale * np.array([[cos, -sin], [sin, cos]])
        transform[2, 2] = scale
        transform[:2, 3] = slide
        moved = trimesh.transform_points(model, transform)
        to_model, nearest_model = cKDTree(moved).query(target)
        to_target, nearest_target = target_tree.query(moved)
        keep_a = to_model < np.percentile(to_model, 88)
        keep_b = to_target < np.percentile(to_target, 70)
        a = np.vstack([model[nearest_model[keep_a]], model[keep_b]])
        b = np.vstack([target[keep_a], target[nearest_target[keep_b]]])
        a0, b0 = a[:, :2] - a[:, :2].mean(0), b[:, :2] - b[:, :2].mean(0)
        h = a0.T @ b0
        angle = np.arctan2(h[0, 1] - h[1, 0], h[0, 0] + h[1, 1])
        turn = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
        scale = (((a0 @ turn.T) * b0).sum() + (a[:, 2] * b[:, 2]).sum()) / ((a0**2).sum() + (a[:, 2] ** 2).sum())
        slide = b[:, :2].mean(0) - scale * turn @ a[:, :2].mean(0)
    return transform


class Scene:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.info = json.loads((self.folder / "object.json").read_text(encoding="utf-8"))
        data = np.load(self.folder / "measured.npz")
        self.R, self.t, self.f, self.c = data["R"], data["t"], data["f"], data["c"]
        self.centers = np.einsum("nji,nj->ni", self.R, -self.t)
        self.measured = trimesh.Trimesh(data["vertices"].astype(float), data["faces"], process=False)
        self.bounds, self.trusted = data["bounds"], data["trusted"]  # 3 axes x (low, high); is the size reliable?
        self.photos = [self._read(f"photos/view-{i + 1}.jpg", cv2.IMREAD_COLOR) for i in VIEWS]
        self.masks = [self._read(f"masks/view-{i + 1}.png", cv2.IMREAD_GRAYSCALE) > 127 for i in VIEWS]
        self._target = sample_above_ground(self.measured)

    def _read(self, name, mode):
        image = cv2.imread(str(self.folder / name), mode)
        if image is None:
            raise FileNotFoundError(self.folder / name)
        return image

    def place(self, parts):
        """Lay the model on the measured surface. Returns the 4x4 transform model -> object."""
        mesh = rest_on_ground(merge(parts)[0])
        down = np.eye(4)
        down[2, 3] = -min(v[:, 2].min() for v, _ in parts.values())
        return align_on_ground(sample_above_ground(mesh), self._target) @ down

    def place_any_heading(self, parts):
        """Same, for a model made elsewhere: the quarter turn whose outlines fit best. Returns (parts, transform)."""
        best = None
        for quarter in range(4):
            turn = trimesh.transformations.rotation_matrix(np.pi / 2 * quarter, [0, 0, 1])
            turned = {name: (trimesh.transform_points(v, turn), f) for name, (v, f) in parts.items()}
            transform = self.place(turned)
            score = self.outline_score(turned, transform)
            if best is None or score > best[0]:
                best = (score, turned, transform)
        return best[1:]

    def seen_parts(self, parts, transform, view, step=1):
        """Number of the part seen at each pixel, -1 where there is nothing."""
        mesh, part_of_face = merge(parts)
        mesh.apply_transform(transform)
        height, width = self.masks[view].shape
        y, x = np.mgrid[0:height:step, 0:width:step]
        pixels = np.c_[x.ravel(), y.ravel()] + step / 2
        rays = np.c_[(pixels - self.c[view]) / self.f[view], np.ones(len(pixels))] @ self.R[view]
        hit = raycaster(mesh).intersects_first(np.tile(self.centers[view], (len(rays), 1)), rays)
        return np.where(hit >= 0, part_of_face[np.maximum(hit, 0)], -1).reshape(x.shape)

    def outline_score(self, parts, transform):
        """How well the outlines coincide: intersection over union, in %, averaged over the 8 views."""
        scores = []
        for view in VIEWS:
            model = self.seen_parts(parts, transform, view, step=2) >= 0
            real = cv2.resize(self.masks[view].astype(np.uint8), model.shape[::-1], interpolation=cv2.INTER_AREA) > 0
            scores.append(100 * (model & real).sum() / (model | real).sum())
        return float(np.mean(scores))
