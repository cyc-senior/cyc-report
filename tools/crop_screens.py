"""Crop app screenshots to the part the report talks about.

Reads figures/ch3-methodology/screens/<name>.png (from capture_screens.mjs) and writes
<name>-crop.png next to it. The originals stay untouched, so re-running is safe.
Boxes are fractions of the image: (left, top, right, bottom). Most boxes drop the app
sidebar (left ~18.5%) and the empty space under the content.

    python tools/crop_screens.py            # all
    python tools/crop_screens.py swagger    # some
Needs Pillow (pip install pillow).
"""
import sys
from pathlib import Path

from PIL import Image

SCREENS = Path(__file__).resolve().parent.parent / "figures" / "ch3-methodology" / "screens"
NO_SIDEBAR = 0.185

CROPS = {
    "project-new":      (NO_SIDEBAR, 0.065, 0.99, 0.82),
    "design-intent":    (NO_SIDEBAR, 0.065, 1.00, 1.00),
    "project-overview": (NO_SIDEBAR, 0.065, 0.99, 1.00),
    "projects":         (NO_SIDEBAR, 0.065, 0.99, 0.665),
    "story-us4":        (NO_SIDEBAR, 0.065, 1.00, 1.00),
    "prompt":           (NO_SIDEBAR, 0.065, 1.00, 1.00),
    "prompt-drafting":  (NO_SIDEBAR, 0.065, 1.00, 1.00),
    "generate-trace":   (NO_SIDEBAR, 0.065, 1.00, 0.80),
    "swagger":          (0.00, 0.00, 1.00, 0.525),
}


def main(names):
    for name in names or CROPS:
        left, top, right, bottom = CROPS[name]
        src = SCREENS / f"{name}.png"
        im = Image.open(src)
        w, h = im.size
        box = (round(left * w), round(top * h), round(right * w), round(bottom * h))
        out = SCREENS / f"{name}-crop.png"
        im.crop(box).save(out, optimize=True)
        print(f"{out.name}: {box[2] - box[0]}x{box[3] - box[1]}")


if __name__ == "__main__":
    main(sys.argv[1:])
