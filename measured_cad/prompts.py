"""The exact instructions given to the model. Change them here, and say so when you publish a score."""

SYSTEM = (
    "You are an expert in code-based CAD and in reverse-engineering shapes. You answer with a single ```python block."
)

RULES = """- Define PARAMS (a dict of numbers, in millimetres) and build(p), which returns a dict {part name: Workplane}: one entry per real part of the object.
- Axes: Z is up, the ground is at 0. X and Y are horizontal: view 1 is taken from the +X side, view 3 from +Y, view 5 from -X, view 7 from -Y (the even views are in between). The origin is at the centre of the object.
- The scale is unknown: make the whole object 400 mm long along X.
- Allowed imports: cadquery and math. Every part must be a valid solid. All CadQuery techniques are allowed (splines, lofts, sweeps, cuts, fillets, surfaces). Smooth, curved shapes, not boxes.
- One failing part must not make everything fail: protect fragile operations with try/except."""

FIRST = (
    """Here are 8 photos of the same object standing on the ground, taken while walking around it (view 1 to view 8, one eighth of a turn apart). Write the CadQuery program that models it as faithfully as possible: proportions, outline, curves, then details.
"""
    + RULES
    + "\nTake the time to estimate the proportions from the photos before writing."
)

LAST = "Correct everything that is wrong and return the WHOLE program. Same constraints:\n" + RULES

SHEET = 'a sheet showing your current model from 6 angles, one colour per part ("front": seen from +X; "left": seen from +Y)'

PROGRAM = """Here is your program:
```python
<<SOURCE>>
```
"""

ALONE = (
    "First the 8 photos of the object (view 1 to view 8), then "
    + SHEET
    + ". "
    + PROGRAM
    + "Compare the sheet with the photos like a demanding modeller: proportions, outline, curves, position and size of each part, missing parts. "
    + LAST
)

HARNESS = (
    "First the 8 photos of the object (view 1 to view 8), on which a precise calculation has laid your current model using the true position of the camera: in GREEN the real outline, in RED the outline of your model, in thin yellow lines the boundaries between your parts. Wherever red and green separate, your model is wrong. Then "
    + SHEET
    + ". "
    + PROGRAM
    + """MEASUREMENTS, taken from the film, in mm in YOUR axes (precision about 4 mm; the underside is not measured):
<<MEASUREMENTS>>
First correct the proportions and the sections from these measurements, keeping curves with few points, smooth and taut: do not follow every millimetre. Then correct the position and size of each part. """
    + LAST
)

FAILED = """

Your previous answer failed: <<ERROR>>
```python
<<SOURCE>>
```
Correct it and return the whole program."""


def fill(template, **values):
    for name, value in values.items():
        template = template.replace(f"<<{name.upper()}>>", value)
    return template
