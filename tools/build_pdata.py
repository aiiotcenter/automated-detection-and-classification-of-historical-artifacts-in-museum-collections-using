"""Build the Pdata (paintings) or Tdata3 (Turkish museum artifacts) dataset in YOLO format from the auto-labelled photos.
Usage: build_pdata.py            -> Pdata
       build_pdata.py artifacts  -> Tdata3 (same steps, paths from data_raw/artifacts_labelled)

Input : data_raw/paintings_labelled/<class>/{images,labels}  (output of prelabel_paintings.py)
Output: Pdata/data/{train,valid,test}/{images,labels} + data.yaml
        Pdata/data/licence_log.csv  (source, licence and author of every photo used)

Split per class 70 / 20 / 10 with seed 42, so every class is in every split.
Usage (from the tools folder):  .venv/Scripts/python.exe -I build_pdata.py
"""
import csv
import os
import random
import shutil

import numpy as np
from PIL import Image

import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SET = sys.argv[1] if len(sys.argv) > 1 else 'paintings'     # 'paintings' -> Pdata, 'artifacts' -> Tdata3
if SET == 'paintings':
    SRC = os.path.join(ROOT, 'data_raw', 'paintings_labelled')
    LOG = os.path.join(ROOT, 'data_raw', 'commons_paintings', 'licence_log.csv')
    OUT = os.path.join(ROOT, 'Pdata', 'data')
    CLASSES = ['MonaLisa', 'StarryNight', 'NightWatch', 'LastSupper', 'BirthOfVenus']
else:
    SRC = os.path.join(ROOT, 'data_raw', 'artifacts_labelled')
    LOG = os.path.join(ROOT, 'data_raw', 'commons_artifacts', 'licence_log.csv')
    OUT = os.path.join(ROOT, 'Tdata3', 'data')
    CLASSES = ['IshtarGatePanel', 'DeesisMosaic', 'ZoeMosaic', 'ObeliskOfTheodosius',
               'MedusaHead']
SPLITS = (('train', 0.7), ('valid', 0.2), ('test', 0.1))


def ahash(path, n=16):
    g = np.asarray(Image.open(path).convert('L').resize((n, n)), dtype=np.float32)
    return (g > g.mean()).flatten()


def main():
    random.seed(42)
    licences = {os.path.basename(r['file']): r for r in csv.DictReader(open(LOG, encoding='utf-8'))}
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    for s, _ in SPLITS:
        for sub in ('images', 'labels'):
            os.makedirs(os.path.join(OUT, s, sub))
    used, missing_licence = [], []
    for cid, cls in enumerate(CLASSES):
        img_dir = os.path.join(SRC, cls, 'images')
        names = sorted(n for n in os.listdir(img_dir) if n.lower().endswith('.jpg'))
        random.shuffle(names)
        n_valid = round(len(names) * SPLITS[1][1])
        n_test = round(len(names) * SPLITS[2][1])
        parts = {'test': names[:n_test], 'valid': names[n_test:n_test + n_valid], 'train': names[n_test + n_valid:]}
        # No leakage: a valid/test photo that is a near-copy of a train photo moves to train.
        hashes = {n: ahash(os.path.join(img_dir, n)) for n in names}
        for split in ('valid', 'test'):
            for n in list(parts[split]):
                if any(int((hashes[n] != hashes[t]).sum()) <= 10 for t in parts['train']):
                    parts[split].remove(n)
                    parts['train'].append(n)
                    print(f'  {n}: near-copy of a train photo, moved from {split} to train')
        for split, files in parts.items():
            for n in files:
                stem = os.path.splitext(n)[0]
                lines = open(os.path.join(SRC, cls, 'labels', stem + '.txt')).read().split('\n')
                lines = [l for l in lines if l.strip()]
                assert lines and all(int(l.split()[0]) == cid for l in lines), f'bad label {cls}/{n}'
                shutil.copy2(os.path.join(img_dir, n), os.path.join(OUT, split, 'images', n))
                with open(os.path.join(OUT, split, 'labels', stem + '.txt'), 'w') as f:
                    f.write('\n'.join(lines) + '\n')
                row = licences.get(n)
                if row is None:
                    missing_licence.append(n)
                else:
                    used.append({'split': split, **row})
        print(f'{cls:13} train {len(parts["train"]):4}  valid {len(parts["valid"]):4}  test {len(parts["test"]):4}')
    with open(os.path.join(OUT, 'data.yaml'), 'w') as f:
        f.write('path: .\ntrain: train/images\nval: valid/images\ntest: test/images\n'
                f'nc: {len(CLASSES)}\nnames: {CLASSES}\n')
    with open(os.path.join(OUT, 'licence_log.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(used[0].keys()))
        w.writeheader()
        w.writerows(used)
    print('Photos without a licence record:', len(missing_licence), missing_licence[:10])


if __name__ == '__main__':
    main()
