"""Merge the hand-checked Commons photos (Roboflow YOLOv8 export) into the Turkish dataset.

Builds datasets/istanbul_5class_v2 = a copy of istanbul_5class + the new photos.
- New photos go to train (80%) and valid (20%) only, per class, seed 42.
- The test split is the old 48 photos, unchanged, so old and new scores are comparable.
- The class is taken from the file name (the export had a stray class '0' and ids shifted by one).
- Roboflow's file names (Ayasofya_commons_001_jpg.rf.<hash>.jpg) are renamed back to Ayasofya_commons_001.jpg.

Usage: py -3 -I merge_commons.py <export_dir>
"""
import os
import random
import re
import shutil
import sys

EXPORT = sys.argv[1]
OLD = r'C:\senior project\datasets\istanbul_5class'
NEW = r'C:\senior project\datasets\istanbul_5class_v2'
NAMES = ['Ayasofya', 'GalataKulesi', 'KizKulesi', 'Sultanahmet', 'TopkapiSarayi']

if os.path.exists(NEW):
    sys.exit(f'{NEW} already exists; delete it first.')
shutil.copytree(OLD, NEW)

photos = {c: [] for c in NAMES}
for split in ('train', 'valid', 'test'):
    for img in os.listdir(os.path.join(EXPORT, split, 'images')):
        m = re.match(r'(\w+?)_commons_(\d{3})_jpg\.rf\.\w+\.jpg$', img)
        if not m or m.group(1) not in NAMES:
            sys.exit(f'Unexpected file name: {img}')
        lbl = os.path.join(EXPORT, split, 'labels', img[:-4] + '.txt')
        boxes = [l.split() for l in open(lbl).read().splitlines() if l.strip()]
        if not boxes:
            sys.exit(f'No box: {img}')
        photos[m.group(1)].append((f'{m.group(1)}_commons_{m.group(2)}', os.path.join(EXPORT, split, 'images', img), boxes))

random.seed(42)
counts = {}
for cls, items in photos.items():
    items.sort()
    random.shuffle(items)
    n_val = round(len(items) * 0.2)
    for i, (stem, src, boxes) in enumerate(items):
        split = 'valid' if i < n_val else 'train'
        shutil.copy2(src, os.path.join(NEW, split, 'images', stem + '.jpg'))
        with open(os.path.join(NEW, split, 'labels', stem + '.txt'), 'w') as f:
            for b in boxes:
                f.write(' '.join([str(NAMES.index(cls))] + b[1:]) + '\n')
        counts[(cls, split)] = counts.get((cls, split), 0) + 1

for cls in NAMES:
    print(f'{cls}: train +{counts.get((cls, "train"), 0)}, valid +{counts.get((cls, "valid"), 0)}')
