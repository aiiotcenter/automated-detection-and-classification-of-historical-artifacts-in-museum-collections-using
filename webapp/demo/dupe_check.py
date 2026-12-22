"""Checks that new test photos are not in our data. Every image in Edata, Tdata, Pdata (all splits) and data_raw
gets a 256-bit difference hash of the full image, two centre crops and the mirror image; the fingerprints are cached.
A candidate whose closest match differs in 40 bits or fewer (about 16%) is treated as already in our data.
Usage: python dupe_check.py <candidate folder>"""
import glob, os, sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

sys.stdout.reconfigure(encoding='utf-8')
ROOT = Path(r'C:\senior project')
CACHE = Path(__file__).parent / 'dataset_hashes.npz'
LIMIT = 40


def h16(im):
    a = np.asarray(im.convert('L').resize((17, 16), Image.LANCZOS), np.int16)
    return np.packbits((a[:, 1:] > a[:, :-1]).flatten())


def variants(path):
    im = ImageOps.exif_transpose(Image.open(path)).convert('RGB')
    w, h = im.size
    out = [h16(im), h16(ImageOps.mirror(im))]
    for c in (0.85, 0.7):
        dx, dy = int(w * (1 - c) / 2), int(h * (1 - c) / 2)
        out.append(h16(im.crop((dx, dy, w - dx, h - dy))))
    return np.stack(out)


if CACHE.exists():
    z = np.load(CACHE, allow_pickle=True); paths, H = list(z['paths']), z['hashes']
else:
    pats = ['Edata/data/*/images/*', 'Tdata/data/*/images/*', 'Pdata/data/*/images/*']
    files = sorted({str(p) for pat in pats for p in ROOT.glob(pat)} |
                   {str(p) for p in (ROOT / 'data_raw').rglob('*') if p.suffix.lower() in ('.jpg', '.jpeg', '.png', '.webp')})
    paths, hs = [], []
    for p in files:
        try:
            hs.append(variants(p)); paths.append(p)
        except Exception:
            pass
    H = np.stack(hs)
    np.savez(CACHE, paths=np.array(paths), hashes=H)
print('compared against', len(paths), 'images')

bits = np.unpackbits(H, axis=-1)  # (n, 4, 256)
for c in sorted(glob.glob(os.path.join(sys.argv[1], '*.jpg'))):
    cb = np.unpackbits(variants(c), axis=-1)  # (4, 256)
    # every candidate variant against every dataset variant
    d = (cb[None, :, None, :] != bits[:, None, :, :]).sum(-1).min(axis=(1, 2))
    i = int(d.argmin())
    print(f'{os.path.basename(c):18} closest {int(d[i]):3d}/256  {"NEW" if d[i] > LIMIT else "ALREADY IN OUR DATA"}  {os.path.basename(paths[i])[:45]}')
