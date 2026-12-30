# Giving an AI a ruler: the full report

*Walid Belballi, December 2026. The short version is on [walidbelballi.com](https://walidbelballi.com/articles/first-i-built-the-ruler).*

![The real toy and three CAD models made from the same eight images](images/locomotive-3d.webp)

*The number is the average error on four dimensions, checked with a caliper. Red: the outline is off by more than about 2 mm. The couplers are not compared, because they are badly cut out of the film. Spills of the cut-out onto the table are removed.*

A language model can write a CAD model from photos. It is often convincing. Can it be trusted for engineering work, where a part has to be right and not only look right?

In about ten days, with an AI agent (Claude Code) writing most of the code, I built measured-cad: an open source harness that shows the model where it is wrong. This report gives how it was built, what it brings, and everything that was tried on the way, including what failed.

## The idea behind everything: a truth to check against

The obvious way was to collect photos of real objects and measure them by hand. It is slow, every measurement has its own error, and the agent has to wait for a person to judge each result.

I did the opposite: start from objects whose dimensions are already known. A program draws the object, Blender photographs it, the AI only sees the photos, and a program compares its answer with the original. This was in place on the fifth day, before any real photo, and it guided most decisions since.

- The truth is exact, and new objects cost nothing.
- The agent gets a number, not an opinion. It can try an idea and drop it without a person in the loop.
- New objects that were never used for tuning show when the agent has only become good at the exam.

The caliper came last, on a real toy, to check the exam itself. It gave the same ranking.

## In short

1. **The model draws well and measures badly.** On objects of unknown size, Claude Opus made every one of them too narrow, by 2 to 18 %.
2. **Asking it to check its own work changes almost nothing.** On four invented objects, 29 % of the surface was right at the first attempt, and 30 % after two reviews.
3. **Showing it its measured errors changes a lot:** 67 % after two corrections, better on all four objects.
4. **It holds on a real object.** On four dimensions of a toy, measured with a caliper, the average error is 5.5 mm for Claude alone, 2.3 mm with the harness, and 1.4 mm with Claude 3D Builds, Anthropic's own tool.
5. **3D Builds is the reference to aim for.** It reached 99.8 % on the one invented object I gave it. When asked, it said that it had worked out the cameras and laid its model on the photos: the same idea, further developed.
6. **Being right is not being editable.** The same tool gave a locomotive that can be lengthened with one setting, and an invented object with nothing to adjust.

The numbers are small: one toy, four invented objects, one or two runs each. This is a lead, not a proof.

## How it is measured

**The ruler.** A film goes once around the object. A calculation finds where the camera was for each image, then the outlines, an approximate surface and the main dimensions. No language model is involved.

**The score.** For an invented object, I know the exact shape. The model is laid on it with one turn, one slide and one scale, so that wrong proportions stay wrong. The score is the share of the surface closer than 1 % of the object's length, counting both what is missing and what should not be there.

**The three ways to correct.** From the same first attempt:

- *alone*: the model sees the photos and six views of its own work;
- *three sizes*: the same, plus the measured length, width and height;
- *harness*: the photos with both outlines drawn on them, and a table of measured distances.

## Simple mechanical parts

The first attempts were on ten synthetic parts with holes and steps, seen in three photos with a one-euro coin for the scale. The question was how many dimensions were within 0.5 mm.

| | Clean photos | Degraded photos |
|---|---:|---:|
| Claude alone | 67 % | 60 % |
| + measurements and questions to the user | 88 % | 75 % |
| + a calculation that fits the dimensions to the photos | **100 %** | **98 %** |

Claude finds the structure, a plain calculation finds the numbers. This works because the parts are simple. My first blind test had dropped to 86 and 72 %, just when I thought I had finished. Since then, every check is done on objects that were not used to adjust anything.

## Everyday objects and cars, from films

With six films found online under a free licence, the outlines matched at 94 to 98 %. But the scale was unknown, and a good outline says little about the shape between the outlines.

So I tried cars, whose curves cannot be described by a few holes and steps.

- **Calculation alone** put 87 % of the surface in the right place, on average over six objects. It was lumpy, with wavy edges, and could not be edited. It is a good ruler and a bad drawing.
- **Splitting that surface into parts** (doors, windows, wheels): 22 % with tools alone, 63 % with Claude alone, 76 % with both in a loop. Dropped, because the model's own drawing was cleaner.
- **Bending Claude's drawing toward the measured surface:** 39 to 54 %. Dropped: the result was no longer an editable program.

This is where the idea changed: keep the drawing made by the model, and use the measured surface only to tell it where it is wrong.

### One wrong dimension can hide a good drawing

On a car of unknown size, after two corrections:

| Model | Alone | With the harness | Width, alone |
|---|---:|---:|---:|
| Opus | 33 % | 87 % | -18 % |
| Sonnet | 43 % | 63 % | -8 % |
| Haiku | 45 % | 68 % | -4 % |

Alone, the largest model looked like the worst. In fact it drew better, with one wrong width: once the width was corrected, it went from 33 to 74 %. Proportions and drawing should be judged separately.

*Car: ["Car Concept"](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/CarConcept) by Eric Chadwick, Darmstadt Graphics Group GmbH, CC BY 4.0.*

### A famous car is not a fair test

On a well-known American car of the 1960s, the harness brought nothing and made the proportions 3 to 6 % worse. Claude had written a length of 5,462 mm. The published figure is 5,461. It most likely knew the car by heart, better than my ruler did.

It is the reason for the invented objects.

## Invented objects

A program draws them at random: a curved body, then a few parts among a dome, a post, a ring, a wing, a stud. Blender films them on a patterned table, in a real street scene. Nobody can have seen them before.

![Object D seen three times](images/invented-object.jpg)

*Object D. Green: the true outline. Red: the model. "The ruler" is the harness of this repository. [Film](images/invented-object.mp4).*

| Correct surface | A | B | C | D | Average |
|---|---:|---:|---:|---:|---:|
| First attempt | 21 % | 28 % | 34 % | 34 % | 29 % |
| Alone, two corrections | 23 % | 28 % | 33 % | 38 % | 30 % |
| Harness, one correction | 40 % | 68 % | 77 % | 77 % | 65 % |
| Harness, two corrections | 35 % | 76 % | 73 % | 82 % | 67 % |

These runs are in the repository, and the scores can be computed again without any model. They took about 40 minutes for 20 programs.

**This is the second series.** The first one, three days earlier, used instructions in French:

| Correct surface, first series | A | B | C | D | Average |
|---|---:|---:|---:|---:|---:|
| Alone, two corrections | 21 % | 39 % | 67 % | 36 % | 41 % |
| Three sizes, two corrections | 38 % | 41 % | 33 % | 48 % | 40 % |
| Harness, two corrections | 41 % | 71 % | 59 % | 80 % | 63 % |

The average with the harness barely changed. But look at object C: alone, it went from 67 % in one series to 33 % in the other. One run on one object proves nothing.

**A wrong ruler does harm.** In the first series, my height for object C was 10 % off. Given three sizes, the model obeyed and fell from 67 to 33 %. I then changed the ruler so that it compares several clues, and says "uncertain" when they disagree. On ten new objects, it declared 28 dimensions out of 30 reliable, with a worst error of 1.1 %. The second series uses this ruler.

**The second correction is not always good.** On A and C it lowered the score a little. Keeping the best round would be an easy improvement.

## A real locomotive

A toy, filmed for 14 seconds with a phone on a round board. Its full shape is unknown, so there are three measures here: how well the outlines coincide, the overall size found by my ruler, and four dimensions taken with a caliper.

![The locomotive seen three times](images/locomotive.jpg)

| | Average gap between outlines | Outlines in common | Width |
|---|---:|---:|---:|
| First attempt | 3.4 mm | 89.4 % | -14 % |
| Alone, two corrections | 4.2 mm | 87.7 % | -14 % |
| Three sizes, two corrections | 3.0 mm | 90.1 % | 0 % |
| Harness, two corrections | 1.2 mm | 95.5 % | -5 % |
| 3D Builds, first attempt | 1.2 mm | 96.0 % | +1 % |
| 3D Builds, two corrections | 1.2 mm | 96.1 % | -2 % |

- Alone, the model lost the roof in the second correction.
- Three sizes corrected the width, not the drawing.
- Between the harness and 3D Builds, **this ruler cannot name a winner.** My own measured surface, laid on the same film, only reaches 94.7 %. Below that level, I am measuring my own error.

**With a caliper.** Four dimensions, measured by hand on the toy after all the models were made. The values for 3D Builds were read in its own viewer, on the model with two corrections; the others were computed from the models. Every model is brought to the same overall length, 259 mm.

| In mm | Real toy | Claude alone | + measured-cad | 3D Builds |
|---|---:|---:|---:|---:|
| Roof, width | 107.25 | 101.0 | 105.2 | 108 |
| Roof, length | 90.5 | 99.1 | 88.7 | 92.2 |
| Cab, length under the roof | 79.05 | 86.2 | 78.2 | 81.62 |
| Side, top of the tank to the underside of the frame | 56.26 | 56.4 | 51.9 | 55.7 |
| **Average error** | | **5.5** | **2.3** | **1.4** |

- Claude alone is right once and wrong by 6 to 9 mm three times.
- The harness is within about 2 mm on the roof and the cab, and closer than 3D Builds on the length of the cab. It misses the height of the side by 4.4 mm.
- 3D Builds is between 0.6 and 2.6 mm away, and best on average.

The overall length itself was too difficult to measure with a caliper. It comes from the film.

Two doubts remain. The height is marked "uncertain" by the ruler (169 mm, against about 162 by hand). And the scale comes from the board, which measures 35 cm. 3D Builds later measured the one-euro coin in the film 5 % too large, and its four caliper dimensions are on average 1 % too large, so the scale is probably right within one or two per cent. Proportions are not affected.

**Filming, in practice.** With five to eight widely spaced photos, the camera positions could not be found. With a film, every image was placed. A coin is too small to give the scale: the same board came out at 341 mm in one film and 351 in another. And cutting the object out of the image is the fragile step; a few views had to be repaired.

## Claude 3D Builds

Anthropic released 3D Builds in beta on December 21, 2026, while this work was in progress. I gave it the same eight images, and the length of the object. The harness runs did not have the length, but the score ignores the scale.

| Object D | Correct surface | Average gap, on 400 mm |
|---|---:|---:|
| Claude, first attempt (first series) | 36 % | 7.5 mm |
| Harness, two corrections (first series) | 80 % | 2.6 mm |
| 3D Builds, first attempt | **99.8 %** | **0.6 mm** |

Its worst point is 4.8 mm away. The file is in [`results/3d-builds`](../results/3d-builds), and `measured-cad score-file` gives the score again.

**How?** I asked, about the locomotive. It answered that it had marked 109 features, 352 times across the views, solved the eight cameras together, read the sizes of the parts through them, then laid the model over the photos, twice. I have not verified this description. It is the same principle as the harness, built by the model itself for the occasion.

**It also corrected itself.** It had first reported a typical outline error of 1 mm. When asked for the details, it called this number flattering: the outline it used had been started from its own model, so larger errors could be missed. A tool that measures itself is useful. It does not replace an independent measurement.

This test is favourable to it: one object, clean computer images, and regular curves.

## Right, and editable?

A model written as a program should be easy to change. I asked for a locomotive 50 mm longer, by changing only the boiler.

![Before and after](images/longer-boiler.jpg)

- **3D Builds, locomotive:** 259 mm became 309 mm. The parts along the boiler got longer, the front moved forward, and the rest kept its size. It had added a real setting for this, from 0 to 100 mm.
- **Harness, locomotive:** no. Changing the length scales everything. Changing nine parameters makes the boiler longer and leaves the cylinders behind.
- **3D Builds, object D:** the body is a list of coordinates on 33 sections. Very precise, nothing to adjust.

So accuracy and editability are two separate questions. This repository only measures the first one.

## Other models

The harness accepts any model. I only had time for one test with an open model on my own computer: Qwen2.5-VL 7B, on a Mac mini with 16 GB. It did not write a valid CadQuery program in three attempts (a module that does not exist, an unclosed bracket, a function that does not exist). It is a small and older model, and the connection itself works. Larger open models have not been tried. That is the most useful experiment anyone could add.

## What can be said, and what cannot

| Statement | Strength |
|---|---|
| Claude alone gets proportions wrong on an object of unknown size | Good: 6 objects out of 6, always too narrow, and the 4 invented ones twice |
| Measured feedback beats a second look | Fairly good: 9 comparisons out of 10 with Opus on objects of unknown size; the exception is object C in the first series |
| Three overall sizes are enough | False in general |
| The harness helps on an object that the model knows | No, on the one example tried |
| 3D Builds is better than this harness | Clear on one invented object; small difference on the locomotive (1.4 against 2.3 mm, four dimensions) |
| It works with small open models | No, on the one example tried |
| The part can be manufactured and replace the original | Not tested |

Also: the underside and the inside of the objects are not measured. The outlines and the table are always given together, so I don't know which one matters more. And the harness was designed by the same person, with the same AI, that ran the tests. Someone else holding the ruler would be welcome.
