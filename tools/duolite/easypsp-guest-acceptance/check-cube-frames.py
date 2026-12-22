#!/usr/bin/env python3
"""Check two PPSSPPHeadless Cube captures; never reports native display success."""
# SPDX-License-Identifier: 0BSD
import argparse
from pathlib import Path
from PIL import Image


def active_raster(path):
    with Image.open(path, formats=["PNG"]) as img:
        if img.size != (512, 272):
            raise ValueError(f"{path.name}: expected 512×272 PNG, got {img.size!r}")
        return img.convert("RGB").crop((0, 0, 480, 272)).tobytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frame1", type=Path)
    parser.add_argument("frame2", type=Path)
    args = parser.parse_args()
    try:
        frames = [active_raster(p) for p in (args.frame1, args.frame2)]
    except (OSError, ValueError) as error:
        parser.exit(1, f"FAIL: {error}\n")
    colors = [len({buf[i:i+3] for i in range(0, len(buf), 3)}) for buf in frames]
    changing = sum(frames[0][i:i+3] != frames[1][i:i+3] for i in range(0, len(frames[0]), 3))
    if min(colors) <= 4 or changing <= 700:
        parser.exit(1, f"FAIL: software frames static/blank (colors {colors}, changed {changing})\n")
    print(f"PASS (software-only): colors {colors}; changed {changing}/130560 active pixels")


if __name__ == "__main__":
    main()
