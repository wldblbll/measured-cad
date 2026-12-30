# Use your own object

1. **Film one slow turn** around the object, standing still on a flat surface with some texture (wood, a newspaper, a patterned cloth). Extract 40 to 100 images. A few widely spaced photos are not enough: the camera positions could not be recovered in my tests.
2. **Find the cameras** with [COLMAP](https://colmap.github.io/), one shared camera for all the images:
   ```bash
   colmap automatic_reconstructor --image_path images --workspace_path colmap --dense 0 --single_camera 1
   ```
3. **Cut out the object**: one mask per image, same file name in `.png`, object in white. Any tool works. Look at them all: a mask that cuts off a piece of the object makes the measurement wrong.
4. **Build the object folder**:
   ```bash
   pip install -e ".[colmap]"
   measured-cad prepare --colmap colmap/sparse/0 --images images --masks masks --name "My part" --out objects/my-part
   measured-cad run objects/my-part --model openai:your-model
   ```

`run` and `check` work without knowing the true shape. `score` needs `truth.npz`, which only the invented objects have.

The length is set to 400 mm. Only proportions are measured, so multiply by one real dimension of your object.

## How good is this simple measurement?

`prepare` keeps the largest shape that fits inside every outline (a visual hull). On object D, it finds the width within 1.6 % and the height within 0.2 %, but it cannot see hollows: 64 % of its surface is within 1 % of the truth, against 72 % for the measurement shipped with the object.

The shipped measurements were made with a heavier chain (COLMAP, 3D contours, depth from Depth Anything 3, fusion). It is not in this repository. If you have a better surface, from photogrammetry or a scanner, replace `vertices` and `faces` in `measured.npz`, in the same axes.
