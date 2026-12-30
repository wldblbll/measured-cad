# measured-cad

**From photos to an editable CAD model, with an AI that can see its own errors.**

![A real toy locomotive filmed with a phone, and three CAD models made from the same eight images, turning together and then coming apart into their pieces](docs/images/locomotive-3d.webp)

*Average error on four dimensions, checked with a caliper. Red: the outline is off by more than about 2 mm (couplers not compared). The story: [Can you trust a CAD model drawn by AI?](https://walidbelballi.com/articles/can-you-trust-ai-cad).*

A model like Claude can look at eight photos and write a CAD program with named, editable parts. The result looks right. Its dimensions are often wrong, and nothing says so. measured-cad gives it a ruler: on objects it has never seen, the share of the surface in the right place goes **from 29 % to 67 %**.

This repository contains two things:

- **A harness.** It lays the model's own work over the photos, measures the gaps, and shows them to it. The model corrects its program. The harness never touches the drawing.
- **A benchmark.** Four objects drawn at random by a program, that no model can know, with their exact shape. Each attempt gets a score.

It works with any model that reads images and writes Python, including one that runs on your own computer.

## The idea: start from objects whose shape you already know

Measuring real objects by hand is slow and never exact. So a program draws random shapes, Blender photographs them, and the AI only gets the photos. The true shape stays hidden and gives the score, point by point. No human has to say if a result looks good, so an agent can try an idea, get a number, and keep it or drop it.

![The true shape of an invented object in grey, and three models of it coloured by their distance to the truth](docs/images/invented-3d.jpg)

*Green: less than 1 % of the length away from the truth. Orange and red: further.*

## Results on invented objects

Share of the surface within 1 % of the true shape (1 % of the length, so 4 mm on 400 mm). Same first attempt in both cases, then two corrections.

| Claude Opus 5.6 | Object A | Object B | Object C | Object D | Average |
|---|---:|---:|---:|---:|---:|
| First attempt | 21 % | 28 % | 34 % | 34 % | 29 % |
| Looks at its work again, twice | 23 % | 28 % | 33 % | 38 % | 30 % |
| **Sees the measured errors, twice** | **35 %** | **76 %** | **73 %** | **82 %** | **67 %** |

One run per object. An earlier series, with instructions in French, gave 41 % alone and 63 % with the harness.

## Results on a real object

Four dimensions of the toy, measured with a caliper after the models were made. Every model is brought to the same length, 259 mm.

| In mm | Real toy | Claude alone | + measured-cad | 3D Builds |
|---|---:|---:|---:|---:|
| Roof, width | 107.25 | 101.0 | 105.2 | 108 |
| Roof, length | 90.5 | 99.1 | 88.7 | 92.2 |
| Cab, length under the roof | 79.05 | 86.2 | 78.2 | 81.62 |
| Side, top of the tank to the underside of the frame | 56.26 | 56.4 | 51.9 | 55.7 |
| **Average error** | | **5.5** | **2.3** | **1.4** |

3D Builds is Anthropic's own tool, released in December 2026. It is the reference to aim for: 99.8 % on object D, where this harness reaches 82 %. On the locomotive the two are close. Between the first column and the second, you see what a simple ruler brings to a strong model. Between the second and the third, what is left to build, in the open.

A small open model, Qwen2.5-VL 7B on a Mac mini with 16 GB, did not write a valid program in 3 attempts on object D. Larger ones have not been tried.

**The score to beat is 67 %.** The [full report](docs/REPORT.md) has every attempt, including those that failed.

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
- More objects, harder photos, and more real parts measured with a caliper.
- Score something else than accuracy: can the model still be edited?

Issues and pull requests are welcome. If you publish a score, please give all four objects and every run, not only the best.

## Licence

Code, objects and results: [Apache 2.0](LICENSE). The street in the background of the photos is "Urban Street 01" from [Poly Haven](https://polyhaven.com/a/urban_street_01), CC0. This project is not affiliated with Anthropic.
