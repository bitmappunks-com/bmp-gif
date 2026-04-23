#!/usr/bin/env python3
"""Render an ITEM's preview.gif and sheet.png from its anim.json.

Usage:
  python3 render-anim.py                    # render every item under traits/ITEM/
  python3 render-anim.py 1720               # render one item by id
  python3 render-anim.py 1720-cigarette     # render by folder name
  python3 render-anim.py traits/ITEM/1720-cigarette   # render by path

Outputs written next to anim.json:
  sheet.png    — 8 frames horizontally, transparent background
  preview.gif  — 8 frames composited on top of a reference BASE (dark background,
                 shared palette → no inter-frame flicker)
"""
import json
import os
import re
import sys
from PIL import Image

ROOT = os.path.dirname(os.path.abspath(__file__))
ITEM_DIR = os.path.join(ROOT, "traits", "ITEM")
BASE_DIR = os.path.join(ROOT, "traits", "BASE")
PREVIEW_BASE = "51-almond_female"

CANVAS = 24
FRAMES = 8
SCALE = 6
GIF_MS = 120

_RGBA_RE = re.compile(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*([\d.]+))?\s*\)")


def parse_color(s):
    if not isinstance(s, str):
        return None
    m = _RGBA_RE.match(s)
    if not m:
        return None
    a = float(m.group(4) or "1")
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), int(a * 255))


def load_base_rgba(folder=PREVIEW_BASE):
    trait = json.load(open(os.path.join(BASE_DIR, folder, "trait.json")))
    img = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    px = img.load()
    for layer in sorted(trait["layerPixels"], key=lambda L: L["zIndex"]):
        ar = layer["activeRegion"]
        for dy, row in enumerate(layer["pixels"]):
            for dx, p in enumerate(row):
                x, y = ar["xTL"] + dx, ar["yTL"] + dy
                if not (0 <= x < CANVAS and 0 <= y < CANVAS):
                    continue
                if isinstance(p, str):
                    c = parse_color(p)
                elif isinstance(p, int) and p >= 0:
                    c = parse_color(trait["palette"][p])
                else:
                    c = None
                if c and c[3] > 0:
                    px[x, y] = (c[0], c[1], c[2], 255)
    return img


def frame_to_rgba(frame_pixels):
    img = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    px = img.load()
    for rec in frame_pixels:
        x, y = rec["x"], rec["y"]
        if not (0 <= x < CANVAS and 0 <= y < CANVAS):
            continue
        c = parse_color(rec["color"])
        if c is None:
            continue
        px[x, y] = (c[0], c[1], c[2], 255)
    return img


def save_sheet(frames, path):
    sheet = Image.new("RGBA", (CANVAS * FRAMES * SCALE, CANVAS * SCALE), (0, 0, 0, 0))
    for i, fr in enumerate(frames):
        im = frame_to_rgba(fr).resize((CANVAS * SCALE, CANVAS * SCALE), Image.NEAREST)
        sheet.paste(im, (i * CANVAS * SCALE, 0), im)
    sheet.save(path)


def save_gif(frames, path, base_im=None):
    if base_im is None:
        base_im = load_base_rgba()
    comps = []
    for fr in frames:
        bg = Image.new("RGB", (CANVAS, CANVAS), (34, 34, 40))
        bg.paste(base_im, (0, 0), base_im)
        fim = frame_to_rgba(fr)
        bg.paste(fim, (0, 0), fim)
        comps.append(bg.resize((CANVAS * SCALE, CANVAS * SCALE), Image.NEAREST))
    # shared palette across all frames so no inter-frame flicker
    tile = Image.new("RGB", (CANVAS * SCALE, CANVAS * SCALE * len(comps)))
    for i, im in enumerate(comps):
        tile.paste(im, (0, i * CANVAS * SCALE))
    pal_src = tile.quantize(colors=255, method=Image.MEDIANCUT, dither=Image.NONE)
    fp = [im.quantize(palette=pal_src, dither=Image.NONE) for im in comps]
    fp[0].save(
        path,
        save_all=True,
        append_images=fp[1:],
        duration=GIF_MS,
        loop=0,
        disposal=0,
        optimize=False,
    )


def render_item(item_dir, base_im=None):
    anim_path = os.path.join(item_dir, "anim.json")
    if not os.path.exists(anim_path):
        print(f"  skip {os.path.basename(item_dir)} — no anim.json")
        return False
    anim = json.load(open(anim_path))
    frames = anim["frames"]
    save_sheet(frames, os.path.join(item_dir, "sheet.png"))
    save_gif(frames, os.path.join(item_dir, "preview.gif"), base_im)
    print(f"  ✓ {os.path.basename(item_dir)}  ({len(frames)} frames)")
    return True


def resolve_item_dir(arg):
    """Accept: numeric id, folder name, or explicit path."""
    if os.path.isdir(arg) and os.path.exists(os.path.join(arg, "anim.json")):
        return arg
    for folder in os.listdir(ITEM_DIR):
        if folder == arg or folder.split("-", 1)[0] == arg:
            return os.path.join(ITEM_DIR, folder)
    return None


def main(argv):
    base_im = load_base_rgba()
    if len(argv) > 1:
        for a in argv[1:]:
            d = resolve_item_dir(a)
            if d is None:
                print(f"no match: {a}")
                continue
            render_item(d, base_im)
    else:
        folders = sorted(os.listdir(ITEM_DIR), key=lambda s: int(s.split("-", 1)[0]))
        print(f"rendering {len(folders)} items:")
        for folder in folders:
            render_item(os.path.join(ITEM_DIR, folder), base_im)


if __name__ == "__main__":
    main(sys.argv)
