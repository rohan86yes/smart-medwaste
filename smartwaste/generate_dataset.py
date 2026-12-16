"""Generate a labelled demo dataset of medical waste images.

There is no small, freely licensed medical waste dataset we can ship inside a
zip, so this script draws simple synthetic pictures of each waste item
(syringes, needles, gloves, tubing, gauze, vials, paper) with random position,
size, rotation, colour, lighting and background noise. It lets the whole
pipeline run end to end on any laptop.

To use real photos instead, put them in data/dataset/<category>/*.jpg
(same folder names as in config.CATEGORIES) and run train.py again.

Usage:  python -m smartwaste.generate_dataset --per-class 220
"""
import argparse
import math
import random
import shutil

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .config import CATEGORIES, DATASET_DIR, SAMPLES_DIR

S = 128  # canvas size


def jitter(c, amt=20):
    return tuple(max(0, min(255, v + random.randint(-amt, amt))) for v in c)


def background():
    # a steel tray, a blue drape or a white counter
    base = random.choice([(150, 155, 160), (70, 110, 150), (225, 225, 220), (120, 140, 120), (185, 175, 160)])
    arr = np.full((S, S, 3), jitter(base, 25), dtype=np.int16)
    arr += np.random.randint(-12, 13, (S, S, 3))
    # soft lighting gradient
    g = np.linspace(-20, 20, S).reshape(1, S, 1) * random.choice([-1, 1])
    arr += g.astype(np.int16) if random.random() < 0.5 else g.transpose(1, 0, 2).astype(np.int16)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")


def layer():
    return Image.new("RGBA", (S, S), (0, 0, 0, 0))


def draw_syringe():
    im = layer(); d = ImageDraw.Draw(im)
    L = random.randint(48, 72); w = random.randint(12, 18); cx, cy = S // 2, S // 2
    x0 = cx - (L + 22) // 2
    d.rectangle([x0, cy - w // 2, x0 + L, cy + w // 2], fill=jitter((235, 240, 245), 10) + (230,), outline=(120, 120, 130, 255))
    for i in range(6):  # scale marks
        x = x0 + 8 + i * (L - 16) // 6
        d.line([x, cy - w // 2, x, cy - w // 2 + 4], fill=(40, 40, 40, 255))
    plunger = random.choice([(30, 30, 30), (200, 200, 200), (60, 90, 200)])
    d.rectangle([x0 + L, cy - 3, x0 + L + random.randint(14, 22), cy + 3], fill=plunger + (255,))
    d.rectangle([x0 + L + 18, cy - w // 2 - 2, x0 + L + 22, cy + w // 2 + 2], fill=plunger + (255,))
    d.rectangle([x0 - 7, cy - 2, x0, cy + 2], fill=(210, 210, 215, 255))  # nozzle, no needle
    return im


def draw_needle():
    im = layer(); d = ImageDraw.Draw(im)
    L = random.randint(45, 75); cy = S // 2; x0 = S // 2 - (L + 16) // 2
    hub = random.choice([(255, 140, 0), (40, 170, 60), (40, 90, 220), (240, 220, 40), (230, 60, 140)])
    d.line([x0, cy, x0 + L, cy], fill=jitter((120, 125, 135), 15) + (255,), width=2)
    d.polygon([(x0 + L, cy - 6), (x0 + L + 16, cy - 4), (x0 + L + 16, cy + 4), (x0 + L, cy + 6)], fill=hub + (255,))
    if random.random() < 0.4:  # a second scattered sharp (scalpel blade style)
        bx, by = random.randint(20, 100), random.randint(20, 100)
        d.polygon([(bx, by), (bx + 25, by + 4), (bx + 4, by + 9)], fill=(210, 210, 220, 255))
    return im


def draw_gloves():
    im = layer(); d = ImageDraw.Draw(im)
    col = random.choice([(70, 120, 220), (130, 90, 200), (245, 245, 240), (230, 215, 170)])
    col = jitter(col, 15) + (255,)
    cx, cy = S // 2, S // 2 + 12
    d.ellipse([cx - 22, cy - 20, cx + 22, cy + 24], fill=col)
    d.rectangle([cx - 14, cy + 15, cx + 14, cy + 45], fill=col)  # cuff
    for i, ang in enumerate([-40, -15, 0, 15, 35]):
        a = math.radians(ang - 90)
        ln = 30 if i else 20
        sx, sy = cx + math.cos(a) * 15, cy + math.sin(a) * 12
        ex, ey = sx + math.cos(a) * ln, sy + math.sin(a) * ln
        d.line([sx, sy, ex, ey], fill=col, width=9)
        d.ellipse([ex - 4, ey - 4, ex + 4, ey + 4], fill=col)
    return im


def draw_iv_tubing():
    im = layer(); d = ImageDraw.Draw(im)
    col = jitter((225, 235, 240), 12) + (220,)
    amp, freq, ph = random.randint(10, 30), random.uniform(0.04, 0.09), random.uniform(0, 6)
    pts = [(x, S / 2 + amp * math.sin(freq * x + ph) + 15 * math.sin(0.02 * x)) for x in range(5, S - 5, 2)]
    d.line(pts, fill=(140, 150, 160, 255), width=6)
    d.line(pts, fill=col, width=4)
    x, y = pts[len(pts) // 3]
    d.rectangle([x - 6, y - 12, x + 6, y + 12], fill=(235, 240, 245, 240), outline=(120, 120, 130, 255))  # drip chamber
    x, y = pts[-1]
    d.rectangle([x - 8, y - 4, x, y + 4], fill=random.choice([(255, 255, 255), (60, 140, 230)]) + (255,))  # connector
    return im


def draw_soiled_dressing():
    im = layer(); d = ImageDraw.Draw(im)
    w, h = random.randint(45, 70), random.randint(45, 70); cx, cy = S // 2, S // 2
    base = jitter((245, 242, 232), 8)
    d.rectangle([cx - w // 2, cy - h // 2, cx + w // 2, cy + h // 2], fill=base + (255,))
    for k in range(cx - w // 2, cx + w // 2, 4):  # gauze weave
        d.line([k, cy - h // 2, k, cy + h // 2], fill=(215, 212, 200, 255))
    for k in range(cy - h // 2, cy + h // 2, 4):
        d.line([cx - w // 2, k, cx + w // 2, k], fill=(215, 212, 200, 255))
    for _ in range(random.randint(2, 5)):  # blood stains
        r = random.randint(5, 15)
        sx, sy = cx + random.randint(-w // 3, w // 3), cy + random.randint(-h // 3, h // 3)
        stain = random.choice([(160, 20, 20), (120, 30, 25), (180, 60, 40), (140, 90, 40)])
        d.ellipse([sx - r, sy - r * 0.7, sx + r, sy + r * 0.7], fill=stain + (200,))
    return im


def draw_glass_vial():
    im = layer(); d = ImageDraw.Draw(im)
    w, h = random.randint(18, 28), random.randint(40, 60); cx, cy = S // 2, S // 2 + 5
    glass = random.choice([(180, 110, 40), (210, 230, 240), (160, 200, 220)])
    d.rounded_rectangle([cx - w // 2, cy - h // 2, cx + w // 2, cy + h // 2], radius=4, fill=glass + (190,), outline=(90, 90, 100, 255))
    d.rectangle([cx - w // 4, cy - h // 2 - 6, cx + w // 4, cy - h // 2], fill=glass + (200,))  # neck
    cap = random.choice([(170, 170, 180), (200, 40, 40), (40, 90, 200), (220, 200, 60)])
    d.rectangle([cx - w // 3, cy - h // 2 - 14, cx + w // 3, cy - h // 2 - 6], fill=cap + (255,))
    d.line([cx - w // 2 + 4, cy - h // 2 + 4, cx - w // 2 + 4, cy + h // 2 - 4], fill=(255, 255, 255, 200), width=2)  # glint
    if random.random() < 0.5:
        d.rectangle([cx - w // 2 + 2, cy - 6, cx + w // 2 - 2, cy + 8], fill=(250, 250, 250, 255))  # label
    return im


def draw_general_waste():
    im = layer(); d = ImageDraw.Draw(im)
    cx, cy = S // 2, S // 2
    col = random.choice([(240, 238, 230), (190, 150, 100), (230, 60, 50), (60, 180, 90), (250, 200, 40)])
    n = random.randint(7, 11)
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        r = random.randint(20, 38)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    d.polygon(pts, fill=jitter(col, 15) + (255,), outline=(90, 90, 90, 255))
    for _ in range(random.randint(3, 6)):  # crumple folds / print
        a, b = random.choice(pts), random.choice(pts)
        d.line([a, b], fill=jitter(col, 50) + (255,), width=1)
    return im


DRAWERS = {
    "syringe": draw_syringe,
    "gloves": draw_gloves,
    "iv_tubing": draw_iv_tubing,
    "needle": draw_needle,
    "soiled_dressing": draw_soiled_dressing,
    "glass_vial": draw_glass_vial,
    "general_waste": draw_general_waste,
}


def make_image(category):
    bg = background()
    item = DRAWERS[category]()
    scale = random.uniform(0.8, 1.2)
    item = item.resize((int(S * scale), int(S * scale)), Image.BICUBIC)
    item = item.rotate(random.uniform(0, 360), resample=Image.BICUBIC, expand=False)
    ox = (S - item.width) // 2 + random.randint(-12, 12)
    oy = (S - item.height) // 2 + random.randint(-12, 12)
    bg.paste(item, (ox, oy), item)
    img = bg.convert("RGB")
    if random.random() < 0.3:
        img = img.filter(ImageFilter.GaussianBlur(random.uniform(0.3, 1.0)))
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-class", type=int, default=220)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    random.seed(args.seed); np.random.seed(args.seed)

    if DATASET_DIR.exists():
        shutil.rmtree(DATASET_DIR)
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    for cat in CATEGORIES:
        out = DATASET_DIR / cat
        out.mkdir(parents=True)
        for i in range(args.per_class):
            make_image(cat).save(out / f"{cat}_{i:04d}.png")
        # a few unseen samples for trying the dashboard
        for j in range(2):
            make_image(cat).save(SAMPLES_DIR / f"{cat}_sample{j + 1}.png")
        print(f"  {cat:16s} {args.per_class} images")
    print(f"Dataset written to {DATASET_DIR}")


if __name__ == "__main__":
    main()
