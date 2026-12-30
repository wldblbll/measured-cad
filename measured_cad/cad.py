"""Run the CadQuery program written by a model, in a separate process, and turn it into meshes.

The program is checked first: only `cadquery` and `math` can be imported, and names that reach outside are refused.
This stops accidents, not a determined attacker. For a model you do not trust, run everything inside a container.
"""
import ast
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh

FORBIDDEN = {
    "open", "eval", "exec", "compile", "getattr", "setattr", "delattr", "globals", "locals", "vars", "input",
    "breakpoint", "exporters", "importers",
}  # fmt: skip


def extract(answer):
    """The last ```python block of an answer."""
    blocks = re.findall(r"```(?:python|py)?[ \t]*\n(.*?)```", answer, re.S)
    if not blocks:
        raise ValueError("the answer contains no ```python block")
    return blocks[-1]


def check(source):
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            modules = [node.module]
        else:
            modules = []
        if any(module not in ("cadquery", "math") for module in modules):
            raise ValueError(f"import refused: {modules}")
        name = node.id if isinstance(node, ast.Name) else node.attr if isinstance(node, ast.Attribute) else ""
        if (name.startswith("__") and name != "__name__") or name in FORBIDDEN:
            raise ValueError(f"name refused: {name}")


def build(source, timeout=600, step=None):
    """Program -> {part name: (vertices, faces)}. Optionally writes a STEP file as well."""
    check(source)
    with tempfile.TemporaryDirectory() as folder:
        program, meshes = Path(folder, "program.py"), Path(folder, "parts.npz")
        program.write_text(source, encoding="utf-8")
        command = [sys.executable, "-m", "measured_cad.cad", str(program), str(meshes)] + ([str(step)] if step else [])
        try:
            done = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise ValueError(f"the program ran for more than {timeout} s") from None
        if done.returncode:
            raise ValueError((done.stderr.strip().splitlines() or ["the program crashed"])[-1])
        return load_parts(meshes)


def load_parts(path):
    data = np.load(path)
    return {str(n): (data[f"v{i}"], data[f"f{i}"]) for i, n in enumerate(data["names"])}


def save_parts(path, parts):
    arrays = {}
    for i, (vertices, faces) in enumerate(parts.values()):
        arrays[f"v{i}"], arrays[f"f{i}"] = np.asarray(vertices, np.float32), np.asarray(faces, np.int32)
    np.savez_compressed(path, names=np.array(list(parts)), **arrays)


def load_model(path):
    """A model made with any tool: a mesh (STL, 3MF, OBJ, PLY, GLB) or a STEP file."""
    if Path(path).suffix.lower() in (".step", ".stp"):
        import cadquery

        solids = cadquery.importers.importStep(str(path)).solids().vals()
        return {f"part_{i}": tessellate(solid) for i, solid in enumerate(solids, 1)}
    loaded = trimesh.load(path)
    meshes = loaded.dump() if isinstance(loaded, trimesh.Scene) else [loaded]
    return {f"part_{i}": (np.array(m.vertices, float), np.array(m.faces)) for i, m in enumerate(meshes, 1)}


def merge(parts):
    """All parts in one mesh, and the part number of each face."""
    vertices, faces, part_of_face, offset = [], [], [], 0
    for i, (v, f) in enumerate(parts.values()):
        vertices.append(v)
        faces.append(np.asarray(f) + offset)
        part_of_face.append(np.full(len(f), i))
        offset += len(v)
    return trimesh.Trimesh(np.vstack(vertices), np.vstack(faces), process=False), np.concatenate(part_of_face)


def tessellate(shape):
    points, triangles = shape.tessellate(0.3, 0.12)
    mesh = trimesh.Trimesh([p.toTuple() for p in points], triangles, process=False)
    mesh.merge_vertices(digits_vertex=5)
    return np.array(mesh.vertices), np.array(mesh.faces)


def _run(program, output, step=None):
    """Runs in the separate process."""
    import cadquery as cq

    source = Path(program).read_text(encoding="utf-8")
    check(source)
    env = {"__name__": "program"}
    exec(compile(source, "program.py", "exec"), env)  # noqa: S102 - checked just above
    result = env["build"]({k: float(v) for k, v in env["PARAMS"].items()})
    parts, failed, assembly = {}, [], cq.Assembly()
    for name, work in (result if isinstance(result, dict) else {"part": result}).items():
        try:
            if isinstance(work, cq.Workplane):
                work = work.combine().val() if len(work.vals()) > 1 else work.val()
            vertices, faces = tessellate(work)
            if not len(faces):
                raise ValueError("empty part")
            parts[str(name)] = (vertices, faces)
            assembly.add(work, name=str(name))
        except Exception as error:  # noqa: BLE001 - one bad part must not lose the others
            failed.append(f"{name}: {error}")
    if not parts:
        raise ValueError(f"no valid part: {failed}")
    save_parts(output, parts)
    if step:
        assembly.save(str(step), exportType="STEP")


if __name__ == "__main__":
    _run(*sys.argv[1:])
