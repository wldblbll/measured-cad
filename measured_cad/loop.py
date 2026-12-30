"""The loop: photos -> first model -> measured errors -> corrected model."""
import json
import time
from pathlib import Path

import cv2

from . import cad, feedback, prompts
from .models import connect

VARIANTS = ("alone", "harness")
ATTEMPTS = 3


def run(scene, model, out, variants=VARIANTS, corrections=2, say=print):
    """Writes one program and one mesh file per round in `out`. A round that exists is never asked again."""
    ask, out = connect(model), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    log_file = out / "log.json"
    log = json.loads(log_file.read_text()) if log_file.exists() else []
    photos = feedback.label(scene.photos)

    def round_(name, text, images):
        program, meshes = out / f"{name}.py", out / f"{name}.npz"
        if program.exists() and meshes.exists():
            return cad.load_parts(meshes)
        request = text
        for attempt in range(1, ATTEMPTS + 1):
            start, source = time.time(), ""
            entry = {"round": name, "attempt": attempt, "model": model}
            answer = ask(prompts.SYSTEM, request, images)
            entry["seconds"] = round(time.time() - start)
            log.append(entry)
            try:
                source = cad.extract(answer)
                parts = cad.build(source)
            except (ValueError, SyntaxError) as error:
                entry["error"] = str(error)[:500]
                say(f"  {name}: attempt {attempt} failed: {entry['error'][:160]}")
                request = text + prompts.fill(prompts.FAILED, error=entry["error"], source=source)
                continue
            finally:
                log_file.write_text(json.dumps(log, indent=1))
            entry["parts"] = len(parts)
            log_file.write_text(json.dumps(log, indent=1))
            cad.save_parts(meshes, parts)
            program.write_text(source, encoding="utf-8")
            say(f"  {name}: {len(parts)} parts, {entry['seconds']} s")
            return parts
        return None

    first = round_("first", prompts.FIRST, photos)
    if first is None:
        return
    for variant in variants:
        parts, name = first, "first"
        for i in range(1, corrections + 1):
            source, sheet = (out / f"{name}.py").read_text(encoding="utf-8"), feedback.sheet(parts)
            name = f"{variant}-{i}"
            if variant == "harness":
                transform = scene.place(parts)
                table = feedback.measurements(scene, parts, transform)
                images = feedback.overlays(scene, parts, transform) + [sheet]
                (out / f"{name}-measurements.txt").write_text(table, encoding="utf-8")
                cv2.imwrite(str(out / f"{name}-view-2.jpg"), images[1])
                text = prompts.fill(prompts.HARNESS, measurements=table, source=source)
            else:
                images, text = photos + [sheet], prompts.fill(prompts.ALONE, source=source)
            parts = round_(name, text, images)
            if parts is None:
                say(f"  {variant}: stopped, no valid program")
                break
