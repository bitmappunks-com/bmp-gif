#!/usr/bin/env python3
"""Apply a named action to a BASE, emit scaled PNG frames + spritesheet.

Usage:
  python3 apply-action.py <action_name> <base_id>
  python3 apply-action.py blink 51
  python3 apply-action.py move 39

Reads: actions/<action_name>/action.json
Reads: traits/BASE/<base_id>-<name>/trait.json
Writes: eye-anim-out/<action_name>/<base_id>-<name>/
  frame-{i}.png ×N
  sheet.png  (N frames horizontally concatenated)

Expression grammar inside ops:
  number literals, python arithmetic, and any key declared in `anchors`.
  e.g.  "eye_l_x + 1"  resolves to 10
"""
import json, os, sys, re
from PIL import Image

CANVAS = 24
SCALE = 8
ROOT = os.path.dirname(os.path.abspath(__file__))

RGBA_RE = re.compile(r'rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*([\d.]+))?\s*\)')

def parse_color(s):
    if not isinstance(s, str): return None
    m = RGBA_RE.match(s)
    if not m: return None
    a = float(m.group(4) or "1")
    return [int(m.group(1)), int(m.group(2)), int(m.group(3)), int(a * 255)]

# ---------- canvas ----------------------------------------------------

def load_base_canvas(trait_path):
    d = json.load(open(trait_path))
    canvas = [[None]*CANVAS for _ in range(CANVAS)]
    for layer in sorted(d["layerPixels"], key=lambda L: L["zIndex"]):
        ar = layer["activeRegion"]
        for dy, row in enumerate(layer["pixels"]):
            for dx, p in enumerate(row):
                x, y = ar["xTL"] + dx, ar["yTL"] + dy
                if not (0 <= x < CANVAS and 0 <= y < CANVAS): continue
                if isinstance(p, str):
                    fg = parse_color(p)
                elif isinstance(p, int) and p >= 0:
                    fg = parse_color(d["palette"][p])
                else:
                    fg = None
                if fg and fg[3] > 0:
                    canvas[y][x] = fg
    return canvas, d

def clone(canvas):
    return [[(p.copy() if p else None) for p in row] for row in canvas]

def to_pil(canvas, scale=SCALE):
    im = Image.new("RGBA", (CANVAS, CANVAS), (0,0,0,0))
    px = im.load()
    for y in range(CANVAS):
        for x in range(CANVAS):
            p = canvas[y][x]
            if p and p[3] > 0:
                px[x, y] = tuple(p)
    return im.resize((CANVAS*scale, CANVAS*scale), Image.NEAREST)

def concat_h(imgs):
    w = sum(im.width for im in imgs); h = max(im.height for im in imgs)
    out = Image.new("RGBA", (w, h), (0,0,0,0))
    xo = 0
    for im in imgs: out.paste(im, (xo, 0)); xo += im.width
    return out

# ---------- action engine ---------------------------------------------

def resolve_anchors(anchors, gender):
    """Turn the `anchors` dict into a flat name -> value map.
    If a value is a dict it must have 'female'/'male' keys; pick per gender."""
    out = {}
    for k, v in anchors.items():
        if isinstance(v, dict):
            if gender not in v:
                raise ValueError(f"anchor {k!r} has no {gender!r} variant")
            out[k] = v[gender]
        else:
            out[k] = v
    return out

SAFE_EVAL = {"__builtins__": {}}
def evalx(expr, env):
    """Evaluate an expression that may be a bare int or a string like 'eye_l_x + 1'."""
    if isinstance(expr, (int, float)): return int(expr)
    if isinstance(expr, str):
        # numbers also come through as strings sometimes
        try:
            return int(eval(expr, SAFE_EVAL, env))
        except Exception as e:
            raise ValueError(f"can't evaluate {expr!r}: {e}")
    raise ValueError(f"bad expr: {expr!r}")

def apply_op(canvas, op, env):
    t = op["op"]
    if t == "set":
        x, y = evalx(op["x"], env), evalx(op["y"], env)
        color = parse_color(op["color"])
        if color is None: raise ValueError(f"bad color {op['color']!r}")
        if 0 <= x < CANVAS and 0 <= y < CANVAS:
            canvas[y][x] = color
    elif t == "swap":
        ax, ay = evalx(op["a"]["x"], env), evalx(op["a"]["y"], env)
        bx, by = evalx(op["b"]["x"], env), evalx(op["b"]["y"], env)
        if 0 <= ax < CANVAS and 0 <= ay < CANVAS and 0 <= bx < CANVAS and 0 <= by < CANVAS:
            canvas[ay][ax], canvas[by][bx] = canvas[by][bx], canvas[ay][ax]
    else:
        raise ValueError(f"unknown op: {t!r}")

def apply_action(base_canvas, action, gender):
    env = resolve_anchors(action.get("anchors", {}), gender)
    frames = []
    for state_idx in action["frames"]:
        state = action["states"][str(state_idx)]
        cv = clone(base_canvas)
        for op in state.get("ops", []):
            apply_op(cv, op, env)
        frames.append(cv)
    return frames

# ---------- CLI -------------------------------------------------------

def main():
    if len(sys.argv) < 3:
        print(__doc__); sys.exit(1)
    action_name, base_id = sys.argv[1], int(sys.argv[2])

    action_path = os.path.join(ROOT, "actions", action_name, "action.json")
    if not os.path.exists(action_path):
        print(f"no action: {action_path}"); sys.exit(1)
    action = json.load(open(action_path))

    base_dir = os.path.join(ROOT, "traits", "BASE")
    match = [f for f in os.listdir(base_dir) if f.startswith(f"{base_id}-")]
    if not match: print(f"no BASE with id {base_id}"); sys.exit(1)
    folder = match[0]
    canvas, trait = load_base_canvas(os.path.join(base_dir, folder, "trait.json"))
    gender = "male" if "_male" in trait["name"] else "female"
    print(f"action={action['name']} base={base_id} ({trait['displayName']}, {gender})")

    frames = apply_action(canvas, action, gender)

    out_dir = os.path.join(ROOT, "eye-anim-out", action_name, folder)
    os.makedirs(out_dir, exist_ok=True)
    pil_frames = [to_pil(f) for f in frames]
    for i, im in enumerate(pil_frames):
        im.save(os.path.join(out_dir, f"frame-{i}.png"))
    concat_h(pil_frames).save(os.path.join(out_dir, "sheet.png"))
    print(f"wrote {len(frames)} frames → {out_dir}")

if __name__ == "__main__":
    main()
