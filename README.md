# measured-cad

**A ruler for the CAD models that language models write from photos.**

A model like Claude can look at eight photos and write a CAD program with named, editable parts. The result looks right. Its dimensions are often wrong, and nothing says so.

This repository does two things:

- **A harness.** It lays the model's own work over the photos, measures the gaps, and shows them to it. The model corrects its program. The harness never touches the drawing.
- **A benchmark.** Four objects drawn at random by a program, that no model can know, with their exact shape. Each attempt gets a score.

It works with any model that reads images and writes Python, including one that runs on your own computer.

![An invented object seen three times, with the real outline in green and the outline of the model in red](docs/images/invented-object.jpg)

## Results

Share of the surface within 1 % of the true shape (1 % of the length, so 4 mm on 400 mm). Same first attempt in both cases, then two corrections.

| Claude Opus 5.6 | Object A | Object B | Object C | Object D | Average |
|---|---:|---:|---:|---:|---:|
| First attempt | 21 % | 28 % | 34 % | 34 % | 29 % |
| Looks at its work again, twice | 23 % | 28 % | 33 % | 38 % | 30 % |
| **Sees the measured errors, twice** | **35 %** | **76 %** | **73 %** | **82 %** | **67 %** |

One run per object. An earlier series, with instructions in French, gave 41 % alone and 63 % with the harness.

| Others, object D only | Correct surface |
|---|---:|
| Claude 3D Builds, first attempt, used by hand | **99.8 %** |
| Qwen2.5-VL 7B, on a Mac mini with 16 GB | no valid program in 3 attempts |

So this harness is not the state of the art: Anthropic's own 3D Builds does much better on the object we tried. It is small, open, and you can see everything it does. **Can you beat 67 %?**

The [full report](docs/REPORT.md) tells the whole story, with the attempts that failed.

## Try it

Python 3.10 to 3.12.

```bash
git clone https://github.com/wldblbll/measured-cad && cd measured-cad
python3 -m venv .venv && source .venv/bin/activate
pip install -e .

# score a run that is already in the repository: no model needed
measured-cad score objects/object-d runs/opus-5.6/object-d

# run your own model, then score it
measured-cad run objects/object-d --model openai:your-vision-model --out runs/mine/object-d
measured-cad score objects/object-d runs/mine/object-d
```

You made a model with another tool? Export it as STEP or STL, with Z up:

```bash
measured-cad score-file objects/object-d my-model.step   # against the true shape
measured-cad check objects/object-d my-model.step        # laid on the photos, with the table of errors
```

- [Plug in another model](docs/ADD_A_MODEL.md): Ollama, vLLM, LM Studio, OpenRouter, Claude Code, or any program of yours
- [Use your own object](docs/OWN_PHOTOS.md)

> [!WARNING]
> The harness runs Python code written by a language model. The code is checked first (only `cadquery` and `math`) and runs in a separate process, but this is not a real sandbox. For a model you do not trust, use a container.

## How it works

```
8 photos ──> model ──> CadQuery program ──> laid over the photos and the measured surface
               ^                                              │
               └──── photos with both outlines + table of errors in mm ◄──┘
```

| File | Role |
|---|---|
| `prompts.py` | the exact instructions |
| `models.py` | the connection to a model |
| `cad.py` | checks and runs the program, one mesh per part |
| `scene.py` | photos, cameras, and the best position of the model: one turn, one slide, one scale. Wrong proportions stay wrong |
| `feedback.py` | what the model is shown |
| `score.py` | comparison with the true shape, never shown to the model |
| `loop.py` | the loop |
| `prepare.py` | builds an object folder from your own photos |

## Ideas worth trying

- Which half of the feedback matters, the outlines or the table?
- Keep the best round instead of the last one: on objects A and C, the second correction did a little harm.
- After the last round, let a plain optimiser adjust the numbers in `PARAMS`.
- Zoom on the worst area instead of showing everything.
- More objects, harder photos, and real parts measured with a caliper.
- Score something else than accuracy: can the model still be edited?

Issues and pull requests are welcome. If you publish a score, please give all four objects and every run, not only the best.

## Licence

Code, objects and results: [Apache 2.0](LICENSE). The street in the background of the photos is "Urban Street 01" from [Poly Haven](https://polyhaven.com/a/urban_street_01), CC0. This project is not affiliated with Anthropic.
