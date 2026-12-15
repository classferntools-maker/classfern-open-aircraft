#!/usr/bin/env python3
"""Classfern house paint for the open aircraft. Our own script (GPL v2 or later in the open-aircraft repo); the repainted
textures stay under the aircraft's own GPL licence (a repaint of a GPL texture is GPL).

What it changes (and nothing else):
  * the maker's and the registration markings are taken off (painted over from the surrounding paint, OpenCV inpainting);
  * the main colour band goes to Classfern Teal #0F6B57 (172: the blue stripes; Cub: the yellow body) keeping the shading;
  * the Cub's black flash goes to Fern Yellow #F4D27A;
  * the Classfern logo goes on (Classfern brand rule of 2 Nov 2026: on white, the teal pill lockup; on teal, the knockout lockup;
    the fern icon on its teal tile). No real airline, Cessna or Piper logo or trade mark is left on the paint.
Usage: python3 -I paint.py c172|cub <source Models folder> <brand svg folder> <out folder>"""
import io, os, subprocess, sys
import numpy as np, cv2
from PIL import Image

TEAL = np.array([15, 107, 87], float); WHITE = np.array([242, 242, 236], float); YELLOW = np.array([244, 210, 122], float)

def load(p): return np.array(Image.open(p).convert('RGBA'))
def save(a, p): Image.fromarray(a.astype(np.uint8), 'RGBA').save(p, optimize=True)

def svg(path, h):
    png = subprocess.run(['rsvg-convert', '-h', str(int(h)), path], capture_output=True, check=True).stdout
    return np.array(Image.open(io.BytesIO(png)).convert('RGBA'))

def paste(dst, logo, cx, cy, rot=0):
    if rot: logo = np.rot90(logo, rot // 90)
    h, w = logo.shape[:2]; x0, y0 = int(cx - w / 2), int(cy - h / 2)
    a = logo[:, :, 3:4] / 255.0; reg = dst[y0:y0 + h, x0:x0 + w, :3].astype(float)
    dst[y0:y0 + h, x0:x0 + w, :3] = reg * (1 - a) + logo[:, :, :3] * a
    dst[y0:y0 + h, x0:x0 + w, 3] = np.maximum(dst[y0:y0 + h, x0:x0 + w, 3], logo[:, :, 3])

def erase(img, boxes, ink):
    """Paint over the markings inside each box (x0, y0, x1, y1): pixels that ink(rgb) says are marking are filled in from around them."""
    rgb = np.ascontiguousarray(img[:, :, :3]); mask = np.zeros(rgb.shape[:2], np.uint8)
    for (x0, y0, x1, y1) in boxes:
        sub = rgb[y0:y1, x0:x1].astype(int); mask[y0:y1, x0:x1] = ink(sub).astype(np.uint8) * 255
    mask = cv2.dilate(mask, np.ones((5, 5), np.uint8))
    out = cv2.inpaint(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), mask, 7, cv2.INPAINT_TELEA)
    img[:, :, :3] = cv2.cvtColor(out, cv2.COLOR_BGR2RGB); return int((mask > 0).sum())

def hsv(img):
    h = cv2.cvtColor(np.ascontiguousarray(img[:, :, :3]).astype(np.uint8), cv2.COLOR_RGB2HSV_FULL).astype(float)
    return h[:, :, 0] * 360 / 256, h[:, :, 1] / 255, h[:, :, 2] / 255

def recolour(img, hue_lo, hue_hi, sat_min, target, vref, region=None):
    """Pixels of one hue band -> the target colour, keeping their light and shade (brightness relative to vref)."""
    H, S, V = hsv(img); w = ((H >= hue_lo) & (H <= hue_hi)).astype(float) * np.clip((S - sat_min) / 0.15, 0, 1)
    if region is not None: w *= region
    new = np.clip(target[None, None, :] * (V / vref)[:, :, None], 0, 255)
    img[:, :, :3] = img[:, :, :3] * (1 - w[:, :, None]) + new * w[:, :, None]; return int((w > 0.5).sum())

def c172(src, brand, out):
    rep = {}
    near_white_ink = lambda s: (s.mean(2) < 222) | ((s.max(2) - s.min(2)) > 30)
    f = load(os.path.join(src, 'fuselage.png'))
    rep['fuselage registration px'] = erase(f, [(1320, 292, 1575, 375), (300, 1398, 555, 1482)], near_white_ink)
    rep['fuselage blue->teal px'] = recolour(f, 195, 255, 0.25, TEAL, 0.40)
    lock = svg(os.path.join(brand, 'classfern-lockup.svg'), 64)
    paste(f, lock, 1447, 333); paste(f, lock, 428, 1440)
    save(f, os.path.join(out, 'c172-fuselage.png'))
    t = load(os.path.join(src, 'tail.png'))
    rep['tail maker marks px'] = erase(t, [(1128, 80, 1202, 144), (203, 916, 270, 977), (1003, 278, 1130, 309), (313, 1113, 438, 1144)], near_white_ink)
    rep['tail blue->teal px'] = recolour(t, 195, 255, 0.25, TEAL, 0.40)
    icon = svg(os.path.join(brand, 'classfern-icon.svg'), 76)
    paste(t, icon, 1165, 115); paste(t, icon, 238, 948)
    save(t, os.path.join(out, 'c172-tail.png'))
    w = load(os.path.join(src, 'wing.png'))
    rep['wing registration px'] = erase(w, [(150, 140, 278, 505), (150, 1525, 278, 1905)], near_white_ink)
    rep['wing blue->teal px'] = recolour(w, 195, 255, 0.25, TEAL, 0.40)
    save(w, os.path.join(out, 'c172-wing.png'))
    for a, b in (('prop.png', 'c172-prop.png'), ('glass-alpha.png', 'c172-glass.png')): save(load(os.path.join(src, a)), os.path.join(out, b))
    return rep

def cub(src, brand, out):
    rep = {}
    t = load(os.path.join(src, 'texture.png'))
    # the small maker emblems (painted over from the yellow around them)
    yellow_ink = lambda s: ~((s[:, :, 0] > 170) & (s[:, :, 1] > 120) & (s[:, :, 2] < 120))
    rep['maker emblems px'] = erase(t, CUB_EMBLEMS, yellow_ink)
    # the black flash on each side -> Fern Yellow (only the long thin dark shapes inside the two bands)
    H, S, V = hsv(t); dark = ((V < 0.35) & (t[:, :, 3] > 0)).astype(np.uint8); flash = np.zeros_like(dark)
    for (x0, y0, x1, y1) in CUB_FLASH_BANDS:
        n, lab, st, _ = cv2.connectedComponentsWithStats(dark[y0:y1, x0:x1], 8)
        for i in range(1, n):
            if st[i, cv2.CC_STAT_WIDTH] > 700: flash[y0:y1, x0:x1][lab == i] = 1
    flash = cv2.dilate(flash, np.ones((3, 3), np.uint8)).astype(float)
    soft = cv2.GaussianBlur(flash, (5, 5), 0)
    rep['flash px'] = int(flash.sum())
    tex = YELLOW[None, None, :] * np.clip(0.75 + 0.25 * (V / max(V[flash > 0].mean() if flash.any() else 0.2, 0.05)), 0.8, 1.05)[:, :, None]
    # yellow body -> teal (the flash is excluded first, so it does not turn teal)
    wing = np.zeros(t.shape[:2]); wing[:, :CUB_WING_X] = 1
    rep['wings yellow->white px'] = recolour(t, 38, 70, 0.45, WHITE, 0.98, region=wing)
    rep['yellow->teal px'] = recolour(t, 38, 70, 0.45, TEAL, 0.98, region=(1 - soft) * (1 - wing))
    t[:, :, :3] = t[:, :, :3] * (1 - soft[:, :, None]) + np.clip(tex, 0, 255) * soft[:, :, None]
    knock = svg(os.path.join(brand, 'classfern-lockup-knockout.svg'), CUB_LOGO_H)
    for (cx, cy, rot) in CUB_LOGOS: paste(t, knock, cx, cy, rot)
    save(t, os.path.join(out, 'cub-texture.png'))
    for a, b in (('propeller.png', 'cub-propeller.png'), ('propeller_slow.png', 'cub-propeller-slow.png'), ('glass-alpha.png', 'cub-glass.png')):
        save(load(os.path.join(src, a)), os.path.join(out, b))
    return rep

# Cub texture (4096 x 4096) places, found by eye on the texture and checked on the rendered model
CUB_EMBLEMS = [(3935, 50, 4010, 120), (1705, 830, 1785, 905)]
CUB_FLASH_BANDS = [(1800, 380, 3720, 680), (1980, 990, 3400, 1100)]
CUB_LOGO_H = 110
CUB_WING_X = 1130          # the wing panels fill the left of the texture: white wings, as on the 172
CUB_LOGOS = [(3000, 560, 0), (2900, 1160, 0)]

if __name__ == '__main__':
    name, src, brand, out = sys.argv[1:5]; os.makedirs(out, exist_ok=True)
    print({'c172': c172, 'cub': cub}[name](src, brand, out))
