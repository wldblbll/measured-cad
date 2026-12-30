import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import numpy as np
import pytest

from measured_cad import cad, feedback, loop
from measured_cad.models import connect
from measured_cad.scene import Scene
from measured_cad.score import Truth

OBJECT = Path(__file__).parent.parent / "objects" / "object-d"
BOX = """import cadquery as cq
PARAMS = {"length": 400, "width": 200, "height": 180}
def build(p):
    return {"body": cq.Workplane("XY").box(p["length"], p["width"], p["height"], centered=(True, True, False))}
"""


@pytest.fixture(scope="module")
def scene():
    return Scene(OBJECT)


def test_program_becomes_parts(tmp_path):
    step = tmp_path / "box.step"
    parts = cad.build(BOX, step=step)
    assert np.allclose(np.ptp(parts["body"][0], axis=0), [400, 200, 180])
    again = cad.load_model(step)
    assert np.allclose(np.ptp(again["part_1"][0], axis=0), [400, 200, 180])


@pytest.mark.parametrize(
    "line", ["import os", "from subprocess import run", "open('x')", "().__class__", "cq.exporters.export(1, 'x')"]
)
def test_dangerous_programs_are_refused(line):
    with pytest.raises(ValueError):
        cad.build(BOX + line)


def test_program_that_fails_says_why():
    with pytest.raises(ValueError, match="division by zero"):
        cad.build(BOX.replace("    return", "    1 / 0\n    return"))


def test_true_shape_scores_100():
    truth = Truth(OBJECT)
    result = truth.score_any_heading({"all": (np.array(truth.mesh.vertices), truth.mesh.faces)})
    assert result["correct_surface"] > 99.9
    assert abs(result["width_error"]) < 0.01


def test_measurements_see_a_narrow_model(scene):
    parts = {"body": (scene.measured.vertices * [1, 0.8, 1], scene.measured.faces)}
    table = feedback.measurements(scene, parts, scene.place(parts))
    assert "Measured extent / yours: X -" in table
    exact = {"body": (scene.measured.vertices, scene.measured.faces)}
    assert scene.outline_score(exact, scene.place(exact)) > scene.outline_score(parts, scene.place(parts)) + 5


def test_loop_with_any_program_as_model(scene, tmp_path):
    fake = tmp_path / "fake.py"
    seen = tmp_path / "seen.txt"
    fake.write_text(
        "import json, sys\nr = json.load(sys.stdin)\n"
        f"open({str(seen)!r}, 'a').write(f\"{{len(r['images'])}} {{'MEASUREMENTS' in r['text']}}\\n\")\n"
        f"print('Here it is\\n```python\\n' + {BOX!r} + '```')\n"
    )
    loop.run(scene, f"command:python3 {fake}", tmp_path / "run", ("harness",), 1, say=lambda *a: None)
    assert (tmp_path / "run" / "harness-1.py").read_text() == BOX
    assert seen.read_text().splitlines() == ["8 False", "9 True"]


def test_openai_compatible_server(monkeypatch):
    received = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            received.update(json.loads(self.rfile.read(int(self.headers["Content-Length"]))), path=self.path)
            body = json.dumps({"choices": [{"message": {"content": "hello"}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("MEASURED_CAD_BASE_URL", f"http://127.0.0.1:{server.server_port}/v1")
    answer = connect("openai:my-model")("system", "text", [np.zeros((10, 10, 3), np.uint8)])
    server.shutdown()
    assert answer == "hello" and received["path"] == "/v1/chat/completions" and received["model"] == "my-model"
    assert received["messages"][1]["content"][0]["image_url"]["url"].startswith("data:image/jpeg;base64,")
