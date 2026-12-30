"""Connect any vision model. A model is a function: (system, text, images) -> text.

A model is named on the command line as `kind:name`:

  openai:NAME      any server that speaks the OpenAI chat format: Ollama, vLLM, LM Studio, llama.cpp, OpenRouter...
                   Address in MEASURED_CAD_BASE_URL (default: Ollama on this computer), key in MEASURED_CAD_API_KEY.
  claude-cli:NAME  the Claude Code command line, with every tool switched off.
  command:PROGRAM  any program of yours: it reads one JSON object on standard input and prints the answer.
"""
import base64
import json
import os
import shlex
import subprocess
import tempfile
import urllib.error
import urllib.request

import cv2

TIMEOUT = 1800  # seconds; a long CAD program from a local model takes time


def jpeg_base64(image, max_width=1400):
    """Encode an OpenCV image, reduced to at most `max_width` pixels."""
    height, width = image.shape[:2]
    if width > max_width:
        image = cv2.resize(image, (max_width, round(height * max_width / width)), interpolation=cv2.INTER_AREA)
    ok, data = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 88])
    if not ok:
        raise ValueError("could not encode an image")
    return base64.b64encode(data.tobytes()).decode()


def openai_compatible(name):
    base_url = os.environ.get("MEASURED_CAD_BASE_URL", "http://localhost:11434/v1").rstrip("/")
    key = os.environ.get("MEASURED_CAD_API_KEY", "")

    def ask(system, text, images):
        content = [
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{jpeg_base64(image)}"}}
            for image in images
        ]
        content.append({"type": "text", "text": text})
        body = {
            "model": name,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}],
        }
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = f"Bearer {key}"
        request = urllib.request.Request(f"{base_url}/chat/completions", json.dumps(body).encode(), headers)
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                answer = json.load(response)
        except urllib.error.HTTPError as error:
            raise RuntimeError(f"the model server answered {error.code}: {error.read()[:300]!r}") from error
        return answer["choices"][0]["message"]["content"] or ""

    return ask


def claude_cli(name):
    def ask(system, text, images):
        content = [
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": jpeg_base64(image)}}
            for image in images
        ]
        content.append({"type": "text", "text": text})
        message = json.dumps({"type": "user", "message": {"role": "user", "content": content}})
        command = [
            "claude", "-p", "--model", name, "--tools", "", "--setting-sources", "", "--strict-mcp-config",
            "--no-session-persistence", "--system-prompt", system,
            "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
        ]  # fmt: skip
        env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
        with tempfile.TemporaryDirectory() as empty:  # nothing to read around it
            done = subprocess.run(
                command, input=message + "\n", capture_output=True, text=True, cwd=empty, env=env, timeout=TIMEOUT
            )
        for line in reversed(done.stdout.splitlines()):
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if event.get("type") == "result":
                if event.get("is_error"):
                    raise RuntimeError(f"claude: {str(event.get('result'))[:300]}")
                return event["result"]
        raise RuntimeError(f"claude gave no answer: {done.stderr[-300:]}")

    return ask


def command(program):
    def ask(system, text, images):
        request = json.dumps({"system": system, "text": text, "images": [jpeg_base64(image) for image in images]})
        done = subprocess.run(shlex.split(program), input=request, capture_output=True, text=True, timeout=TIMEOUT)
        if done.returncode:
            raise RuntimeError(f"{program} failed: {done.stderr[-300:]}")
        return done.stdout

    return ask


KINDS = {"openai": openai_compatible, "claude-cli": claude_cli, "command": command}


def connect(spec):
    """`kind:name` -> ask(system, text, images)."""
    kind, _, name = spec.partition(":")
    if kind not in KINDS or not name:
        raise ValueError(f"unknown model {spec!r}: write it as kind:name, with kind among {', '.join(KINDS)}")
    return KINDS[kind](name)
