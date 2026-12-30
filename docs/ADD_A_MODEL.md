# Plug in another model

The model only needs to read images and write Python. Nothing else in the code depends on who makes it.

**A local model, or any server that speaks the OpenAI chat format** (Ollama, vLLM, LM Studio, llama.cpp, OpenRouter):

```bash
export MEASURED_CAD_BASE_URL=http://localhost:11434/v1   # the default, Ollama on this computer
export MEASURED_CAD_API_KEY=...                          # only if the server asks for one
measured-cad run objects/object-d --model openai:your-vision-model
```

With Ollama, start the server with a large enough context, or the photos are silently cut: `OLLAMA_CONTEXT_LENGTH=32768 ollama serve`.

**Claude Code**, with all its tools switched off: `--model claude-cli:opus`.

**Anything else**: write a small program and pass it with `--model "command:python3 my_model.py"`. It receives one JSON object on standard input and prints the answer:

```python
import json, sys

request = json.load(sys.stdin)  # {"system": "...", "text": "...", "images": ["<base64 jpeg>", ...]}
print(call_my_model(request))   # an answer that contains one ```python block
```

With a local model, no photo leaves your computer. With a remote server, the photos and the measurements are sent to it.

## Publish a score

Run `alone` and `harness` with two corrections on the four objects, without changing `prompts.py`. Give the exact name of the model, all four objects, and every run you made, not only the best one.
