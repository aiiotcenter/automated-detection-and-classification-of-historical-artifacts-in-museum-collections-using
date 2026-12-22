"""Turns the source paintings and coins into 'starlight' images: the picture drawn with points of light on pure black.
The page shows them with mix-blend-mode: screen, so the black becomes see-through and the moving stars show between the dots.
Run: python render_starlight.py   (reads sources/, writes ../frontend/public/art/*.webp)
Sources and licences: sources/credits.json."""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

HERE = Path(__file__).parent
OUT = HERE.parent / 'frontend' / 'public' / 'art'
OUT.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(11)


def blur(a, r):
    return np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), np.float32) / 255


def starlight(lum, mask, long_side, dot=2, gamma=1.2, gain=0.9, name='x'):
    """lum, mask: float arrays 0..1 (same size). Dithers at 1/dot resolution, then enlarges so each dot is visible."""
    h, w = lum.shape
    s = long_side / max(h, w)
    W, H = int(w * s), int(h * s)
    small = (W // dot, H // dot)
    L = Image.fromarray((np.clip(lum * mask, 0, 1) * 255).astype(np.uint8)).resize(small, Image.LANCZOS)
    m = Image.fromarray((np.clip(mask, 0, 1) * 255).astype(np.uint8)).resize(small, Image.LANCZOS)
    L = ImageOps.equalize(L, mask=m.point(lambda v: 255 if v > 80 else 0))
    a = (np.asarray(L, np.float32) / 255) ** gamma * gain * (np.asarray(m, np.float32) / 255)
    d = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).convert('1'), np.float32)  # Floyd-Steinberg
    v = d * (0.4 + 0.6 * rng.random(d.shape) ** 1.3)
    big = np.asarray(Image.fromarray((v * 255).astype(np.uint8)).resize((W, H), Image.NEAREST), np.float32) / 255
    big = np.clip(big * 0.9 + blur(big, 1.6) * 0.55, 0, 1)
    rgb = np.stack([big * 0.93, big * 0.95, big], -1)
    out = Image.fromarray((rgb * 255).astype(np.uint8))
    out.save(OUT / f'{name}.webp', quality=80)
    print(name, out.size, round((OUT / f'{name}.webp').stat().st_size / 1024), 'KB')


def load(name):
    im = Image.open(HERE / 'sources' / f'{name}.jpg').convert('RGB')
    a = np.asarray(im, np.float32) / 255
    return im, a, 0.3 * a[..., 0] + 0.59 * a[..., 1] + 0.11 * a[..., 2]


def object_mask(a, thresh=0.13):
    """Separates a coin from a plain background: colour distance from the border colour, then holes filled."""
    h, w, _ = a.shape
    border = np.concatenate([a[:8].reshape(-1, 3), a[-8:].reshape(-1, 3), a[:, :8].reshape(-1, 3), a[:, -8:].reshape(-1, 3)])
    bg = np.median(border, 0)
    dist = np.sqrt(((blur(a[..., 0], 3)[..., None] * 0 + a - bg) ** 2).sum(-1))
    m = (blur(dist, 4) > thresh).astype(np.uint8) * 255
    mi = Image.fromarray(m).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(9))
    inv = Image.fromarray(255 - np.asarray(mi))          # background = 255
    ImageDraw.floodfill(inv, (0, 0), 128)               # outside region becomes 128
    filled = (np.asarray(inv) != 128).astype(np.float32)  # inside the coin, holes included
    return blur(filled, 2)


# 1. Cabanel, The Fallen Angel: the figure only (warm), heaven and sky removed
im, a, lum = load('cabanel')
warm = blur(np.clip((a[..., 0] - a[..., 2] - 0.05) * 3.5, 0, 1), 4)
starlight(lum, warm, 2400, dot=2, name='fallen-angel')

# 2. Giordano, The Fall of the Rebel Angels: the whole painting; its dark smoke becomes the void
im, a, lum = load('giordano')
lift = np.clip((lum - 0.06) / 0.94, 0, 1)
starlight(lum, np.clip(lift * 4, 0, 1), 2400, dot=2, gamma=1.5, gain=0.85, name='rebel-angels')

# 3. Coins: gods and goddesses
# The coin outline in each photo, as fractions of width/height (left, top, right, bottom), checked by eye.
COIN_BOX = {'athena': (0.11, 0.06, 0.78, 0.92), 'arethusa': (0.015, 0.01, 0.985, 0.99), 'zeus': (0.115, 0.125, 0.895, 0.86)}
for key, (l, t, r, b) in COIN_BOX.items():
    im, a, lum = load(key)
    h, w = lum.shape
    m = Image.new('L', (w, h), 0)
    ImageDraw.Draw(m).ellipse([l * w, t * h, r * w, b * h], fill=255)
    mask = blur(np.asarray(m, np.float32) / 255, max(2, w // 400))
    starlight(lum, mask, 1600, dot=2, gamma=1.15, gain=0.95, name=f'coin-{key}')
