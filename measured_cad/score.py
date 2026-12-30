"""Score a model against the true shape. Never shown to the language model."""
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

from .cad import merge
from .scene import align_on_ground, raycaster, rest_on_ground, sample, sample_above_ground


class Truth:
    """The exact shape of an invented object, and the points of it that the film really shows."""

    def __init__(self, folder):
        data = np.load(Path(folder) / "truth.npz")
        self.mesh = trimesh.Trimesh(data["vertices"].astype(float), data["faces"], process=False)
        self.cameras, self.image = data["cameras"], data["image"]
        self.focal, self.size = float(data["focal"]), float(data["size"])
        points, face = sample(self.mesh, 900000, seed=1)
        normals = self.mesh.face_normals[face]
        seen = self.visible(self.mesh, points, normals)
        self.points, self.normals = points[seen], normals[seen]
        self.tree = cKDTree(self.points)
        some = self.points[np.random.default_rng(0).choice(len(self.points), 30000, False)]
        self.target = some[some[:, 2] > 0.05 * some[:, 2].max()]

    def visible(self, mesh, points, normals):
        """Points inside the frame of at least two cameras, with nothing in front of them."""
        ray, count = raycaster(mesh), np.zeros(len(points), int)
        half = self.image / 2
        for camera in self.cameras[::3]:
            local = (points - camera[:3, 3]) @ camera[:3, :3]  # these cameras look along -Z
            ahead = local[:, 2] < 0
            pixel = np.abs(local[:, :2] / np.where(ahead, -local[:, 2], 1)[:, None] * self.focal)
            direction = camera[:3, 3] - points
            direction /= np.linalg.norm(direction, axis=1, keepdims=True)
            facing = np.abs(np.einsum("ij,ij->i", normals, direction)) > 0.1
            i = np.flatnonzero(ahead & (pixel < half).all(1) & facing)
            count[i] += ~ray.intersects_any(points[i] + direction[i] * 0.002 * self.size, direction[i])
        return count >= 2

    def score(self, parts):
        """Correct surface (%), average gap (% of the size), errors of proportion (%)."""
        mesh = rest_on_ground(merge(parts)[0])
        mesh.apply_transform(align_on_ground(sample_above_ground(mesh), self.target))
        points, face = sample(mesh, 150000, seed=1)
        points = points[self.visible(mesh, points, mesh.face_normals[face])]
        extra = self.tree.query(points, workers=-1)[0] / self.size  # model surface that should not be there
        missing = cKDTree(points).query(self.points, workers=-1)[0] / self.size  # real surface that is not covered
        precision, recall = (extra < 0.01).mean(), (missing < 0.01).mean()
        real, model = np.ptp(self.mesh.vertices, axis=0), np.ptp(mesh.vertices, axis=0)
        result = {
            "correct_surface": 200 * precision * recall / max(precision + recall, 1e-9),
            "average_gap": 50 * (extra.mean() + missing.mean()),
            "width_error": 100 * (model[1] / model[0] / (real[1] / real[0]) - 1),
            "height_error": 100 * (model[2] / model[0] / (real[2] / real[0]) - 1),
        }
        return {name: float(value) for name, value in result.items()}

    def score_any_heading(self, parts):
        """For a model made elsewhere: any scale, any quarter turn on the ground (Z up). The best one counts."""
        best = None
        for quarter in range(4):
            turn = trimesh.transformations.rotation_matrix(np.pi / 2 * quarter, [0, 0, 1])
            turned = {name: (trimesh.transform_points(v, turn), f) for name, (v, f) in parts.items()}
            result = self.score(turned)
            if best is None or result["correct_surface"] > best["correct_surface"]:
                best = result
        return best
