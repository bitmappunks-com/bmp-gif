#!/usr/bin/env python3
"""Apply every action under actions/ to every BASE and build contact sheets
so the whole set can be reviewed at once.

Writes:
  eye-anim-out/<action>/<base_folder>/sheet.png    (3 frames, scaled ×8)
  eye-anim-out/<action>/_contact.png               (all 78 mini-sheets in a grid)
"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont

# reuse engine from apply-action.py
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from importlib.util import spec_from_file_location, module_from_spec
spec = spec_from_file_location("apply_action", os.path.join(os.path.dirname(__file__), "apply-action.py"))
aa = module_from_spec(spec); spec.loader.exec_module(aa)

ROOT = os.path.dirname(os.path.abspath(__file__))
SCALE_MINI = 4       # per-frame scale inside contact sheet
COLS = 6             # bases per row in contact sheet
CELL_PAD = 8
LABEL_H = 18

try:
    FONT = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 12)
except Exception:
    FONT = ImageFont.load_default()

def make_mini_sheet(frames, scale=SCALE_MINI):
    """3 frames side-by-side, scaled."""
    imgs = [aa.to_pil(f, scale) for f in frames]
    return aa.concat_h(imgs)

def build_contact(cells, out_path, title=""):
    # cells = [(label, PIL.Image)]
    n = len(cells)
    rows = (n + COLS - 1) // COLS
    mini_w, mini_h = cells[0][1].size
    cell_w = mini_w + CELL_PAD
    cell_h = mini_h + LABEL_H + CELL_PAD
    W = cell_w * COLS + CELL_PAD
    H = cell_h * rows + CELL_PAD + (24 if title else 0)
    sheet = Image.new("RGB", (W, H), (30, 30, 30))
    draw = ImageDraw.Draw(sheet)
    if title:
        draw.text((CELL_PAD, 4), title, fill=(230, 230, 230), font=FONT)
    y_off = 24 if title else 0
    for i, (label, im) in enumerate(cells):
        r, c = i // COLS, i % COLS
        x = CELL_PAD + c * cell_w
        y = CELL_PAD + y_off + r * cell_h
        sheet.paste(im, (x, y), im if im.mode == "RGBA" else None)
        draw.text((x, y + mini_h + 2), label, fill=(220, 220, 220), font=FONT)
    sheet.save(out_path, optimize=True)
    return (W, H)

def main():
    actions_dir = os.path.join(ROOT, "actions")
    action_names = sorted(d for d in os.listdir(actions_dir)
                          if os.path.isdir(os.path.join(actions_dir, d)))
    base_dir = os.path.join(ROOT, "traits", "BASE")
    bases = sorted(os.listdir(base_dir), key=lambda s: int(s.split('-', 1)[0]))

    for action_name in action_names:
        action = json.load(open(os.path.join(actions_dir, action_name, "action.json")))
        print(f"\n=== action: {action_name} ({len(bases)} bases) ===")
        cells = []
        for folder in bases:
            tid = int(folder.split('-', 1)[0])
            trait_path = os.path.join(base_dir, folder, "trait.json")
            canvas, trait = aa.load_base_canvas(trait_path)
            gender = "male" if "_male" in trait["name"] else "female"
            frames = aa.apply_action(canvas, action, gender)

            # per-base sheet (×8 scale)
            per_out = os.path.join(ROOT, "eye-anim-out", action_name, folder)
            os.makedirs(per_out, exist_ok=True)
            big_sheet = aa.concat_h([aa.to_pil(f) for f in frames])
            big_sheet.save(os.path.join(per_out, "sheet.png"))

            # cell for the contact sheet (×4 scale, smaller)
            cells.append((f"{tid} {trait['displayName']} ({'M' if gender=='male' else 'F'})",
                          make_mini_sheet(frames)))

        contact_path = os.path.join(ROOT, "eye-anim-out", action_name, "_contact.png")
        W, H = build_contact(cells, contact_path, title=f"{action_name}   {len(bases)} bases   frames={action['frames']}")
        print(f"  contact sheet: {contact_path}  ({W}×{H})")

if __name__ == "__main__":
    main()
