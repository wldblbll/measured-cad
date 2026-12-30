"""Command line. `measured-cad --help`"""
import argparse
import json
from pathlib import Path

import cv2

from . import cad, feedback, loop
from .scene import Scene
from .score import Truth

COLUMNS = (
    ("correct_surface", "correct surface", "{:.1f} %"),
    ("average_gap", "average gap", "{:.2f} %"),
    ("width_error", "width", "{:+.1f} %"),
    ("height_error", "height", "{:+.1f} %"),
)


def order(path):
    return ("first", "alone", "harness").index(path.stem.split("-")[0]), path.stem


def command_run(args):
    scene = Scene(args.object)
    out = args.out or Path("runs") / args.model.replace(":", "-").replace("/", "-") / Path(args.object).name
    print(f"{scene.info['name']} with {args.model} -> {out}")
    loop.run(scene, args.model, out, args.variants.split(","), args.corrections)


def command_score(args):
    truth, results = Truth(args.object), {}
    rounds = sorted((p for p in Path(args.run).glob("*.npz")), key=order)
    print("round | " + " | ".join(title for _, title, _ in COLUMNS))
    for path in rounds:
        results[path.stem] = result = truth.score(cad.load_parts(path))
        print(path.stem + " | " + " | ".join(form.format(result[key]) for key, _, form in COLUMNS), flush=True)
    (Path(args.run) / "scores.json").write_text(json.dumps(results, indent=1))


def command_score_file(args):
    result = Truth(args.object).score_any_heading(cad.load_model(args.model_file))
    print(" | ".join(f"{title} {form.format(result[key])}" for key, title, form in COLUMNS))


def command_check(args):
    scene, parts, out = Scene(args.object), cad.load_model(args.model_file), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    parts, transform = scene.place_any_heading(parts)
    for i, image in enumerate(feedback.overlays(scene, parts, transform), 1):
        cv2.imwrite(str(out / f"view-{i}.jpg"), image)
    cv2.imwrite(str(out / "sheet.jpg"), feedback.sheet(parts))
    (out / "measurements.txt").write_text(feedback.measurements(scene, parts, transform), encoding="utf-8")
    print(f"outlines in common: {scene.outline_score(parts, transform):.1f} %. Images and table in {out}")


def command_export(args):
    cad.build(Path(args.program).read_text(encoding="utf-8"), step=Path(args.step).resolve())
    print(args.step)


def command_prepare(args):
    from . import prepare

    prepare.prepare(args.colmap, args.masks, args.images, args.out, args.name)


def main():
    parser = argparse.ArgumentParser(prog="measured-cad", description=__doc__)
    commands = parser.add_subparsers(required=True)

    p = commands.add_parser("run", help="ask a model to write the CAD of an object, then to correct it")
    p.add_argument("object", help="folder of the object, e.g. objects/object-d")
    p.add_argument("--model", required=True, help="kind:name, e.g. openai:qwen3-vl or claude-cli:opus")
    p.add_argument("--variants", default=",".join(loop.VARIANTS), help="alone,harness")
    p.add_argument("--corrections", type=int, default=2)
    p.add_argument("--out", type=Path)
    p.set_defaults(action=command_run)

    p = commands.add_parser("score", help="score every round of a run against the true shape")
    p.add_argument("object")
    p.add_argument("run", help="folder written by `run`")
    p.set_defaults(action=command_score)

    p = commands.add_parser("score-file", help="score a STEP or mesh made with any other tool (Z up)")
    p.add_argument("object")
    p.add_argument("model_file")
    p.set_defaults(action=command_score_file)

    p = commands.add_parser("check", help="lay a STEP or mesh on the photos; no true shape needed (Z up)")
    p.add_argument("object")
    p.add_argument("model_file")
    p.add_argument("--out", default="check")
    p.set_defaults(action=command_check)

    p = commands.add_parser("export", help="turn a program into a STEP file")
    p.add_argument("program")
    p.add_argument("step")
    p.set_defaults(action=command_export)

    p = commands.add_parser("prepare", help="build an object folder from your own photos (needs COLMAP and masks)")
    p.add_argument("--colmap", required=True, help="folder of a COLMAP sparse model")
    p.add_argument("--images", required=True, help="the images given to COLMAP")
    p.add_argument("--masks", required=True, help="one image per photo, same name in .png, object in white")
    p.add_argument("--name", default="My object")
    p.add_argument("--out", required=True)
    p.set_defaults(action=command_prepare)

    args = parser.parse_args()
    args.action(args)


if __name__ == "__main__":
    main()
