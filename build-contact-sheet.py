#!/usr/bin/env python3
"""Build a contact sheet of all ITEM animations, grouped by archetype.

Reads every traits/ITEM/<folder>/anim.json and lays out 8 frames per row,
scaled ×3 on a dark checker background, with per-archetype section headers.

Writes: eye-anim-out/_item_contact.png
"""
import os
import json
import re
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
ITEM_DIR = os.path.join(ROOT, "traits", "ITEM")
SCALE = 3
LABEL_H = 22
PAD = 6
FRAMES = 8
CANVAS = 24

ARCHETYPE_ORDER = ["smoke", "fire", "drip", "spurt", "inflate", "bob", "wag"]

_RGBA_RE = re.compile(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)")

try:
    FONT = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 13)
except Exception:
    FONT = ImageFont.load_default()


def paste_frames(img, frames, x, y):
    for i, fr in enumerate(frames):
        cell = Image.new("RGBA", (CANVAS, CANVAS), (60, 60, 66, 255))
        pxr = cell.load()
        for xx in range(CANVAS):
            for yy in range(CANVAS):
                if (xx // 2 + yy // 2) & 1:
                    pxr[xx, yy] = (75, 75, 82, 255)
        for rec in fr:
            rx, ry = rec["x"], rec["y"]
            if 0 <= rx < CANVAS and 0 <= ry < CANVAS:
                m = _RGBA_RE.match(rec["color"])
                if m:
                    pxr[rx, ry] = (int(m[1]), int(m[2]), int(m[3]), 255)
        cell = cell.resize((CANVAS * SCALE, CANVAS * SCALE), Image.NEAREST)
        img.paste(cell, (x + i * CANVAS * SCALE, y))


def main():
    items = []
    for folder in sorted(os.listdir(ITEM_DIR), key=lambda s: int(s.split("-", 1)[0])):
        anim_path = os.path.join(ITEM_DIR, folder, "anim.json")
        if not os.path.exists(anim_path):
            continue
        anim = json.load(open(anim_path))
        trait = json.load(open(os.path.join(ITEM_DIR, folder, "trait.json")))
        items.append({"folder": folder, "anim": anim, "dn": trait["displayName"]})

    by_arch = {a: [] for a in ARCHETYPE_ORDER}
    for it in items:
        by_arch[it["anim"]["archetype"]].append(it)

    row_w = (CANVAS * FRAMES) * SCALE + 2 * PAD
    row_h = CANVAS * SCALE + LABEL_H + PAD
    n_rows = sum(len(v) for v in by_arch.values())
    n_headers = sum(1 for v in by_arch.values() if v)
    W = row_w
    H = PAD + n_headers * LABEL_H + n_rows * row_h + PAD

    img = Image.new("RGB", (W, H), (35, 35, 40))
    draw = ImageDraw.Draw(img)

    y = PAD
    for arch in ARCHETYPE_ORDER:
        its = by_arch[arch]
        if not its:
            continue
        draw.text((PAD, y), f"── {arch}  ({len(its)} items) ──", fill=(200, 210, 220), font=FONT)
        y += LABEL_H
        for it in its:
            paste_frames(img, it["anim"]["frames"], PAD, y)
            draw.text(
                (PAD, y + CANVAS * SCALE + 2),
                f"{it['anim']['itemId']}  {it['dn']}",
                fill=(200, 200, 210),
                font=FONT,
            )
            y += row_h

    out = os.path.join(ROOT, "eye-anim-out", "_item_contact.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    img.save(out, optimize=True)
    print(f"→ {out}   ({W}×{H})")


if __name__ == "__main__":
    main()
