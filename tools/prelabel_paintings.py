"""Automatic boxes and checks for the painting photos (no hand annotation).

For every downloaded photo in data_raw/commons_paintings/<class>/:
1. YOLO-World (open-vocabulary detector; prompts painting, fresco, mural, artwork, picture frame) proposes
   up to 15 candidate boxes. The whole photo is added as one more candidate (for flat scans).
2. CLIP compares every candidate crop with the reference image of the painting (the main image of its
   Wikipedia article, in data_raw/painting_references/). The box is the candidate most similar to the
   reference; among candidates within 0.02 of the best, the largest is taken, so the box covers the whole
   painting and not one part of it.
3. The photo is kept only if that similarity is >= MIN_SIM (0.80, calibrated by visual review of the
   Mona Lisa photos: below 0.80 every reviewed crop was wrong) and the crop is more similar to its own
   painting than to any of the other four.
4. Near-duplicate photos are removed with a perceptual hash. Flat scans (the painting fills the photo)
   are capped at 40% per class, so the model also learns paintings in rooms, at an angle, with visitors.

Output: data_raw/paintings_labelled/<class>/{images,labels}/ and prelabel_report.csv (kept / rejected, why,
similarity). Usage: py -3 -I prelabel_paintings.py   (run from the tools folder)
"""
import csv
import os
import random
import shutil

import clip
import torch
from PIL import Image
from ultralytics import YOLOWorld

import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SET = sys.argv[1] if len(sys.argv) > 1 else 'paintings'     # 'paintings' (Pdata) or 'artifacts' (Tdata3)
RAW = r'C:\senior project\data_raw'
if SET == 'paintings':
    SRC, REF, OUT = RAW + r'\commons_paintings', RAW + r'\painting_references', RAW + r'\paintings_labelled'
    NAMES = ['MonaLisa', 'StarryNight', 'NightWatch', 'LastSupper', 'BirthOfVenus']
    PROMPTS = ['painting', 'fresco', 'mural', 'artwork', 'picture frame']
else:
    SRC, REF, OUT = RAW + r'\commons_artifacts', RAW + r'\artifact_references', RAW + r'\artifacts_labelled'
    NAMES = ['IshtarGatePanel', 'DeesisMosaic', 'ZoeMosaic', 'ObeliskOfTheodosius',
             'MedusaHead']
    PROMPTS = ['mosaic', 'glazed brick panel', 'obelisk', 'tower', 'stone pillar', 'monument',
               'stone head sculpture', 'relief']
NEAR_BEST = 0.02
SCAN_AREA = 0.92          # box covering more than this share of the photo = flat scan / close-up
if SET == 'paintings':
    MIN_SIM = 0.80
    CHECK_OTHER_CLASSES = True   # reject a photo that looks more like another painting
    MAX_SCAN_SHARE = 0.40
else:
    # Artifacts: the class is already known from the source (museum category or search). CLIP cannot tell the
    # three marble sarcophagi apart, so it only picks the box and drops clear junk; every photo is then
    # checked by eye. Close-ups that fill the photo are not capped here; the visual review decides.
    MIN_SIM = 0.62
    CHECK_OTHER_CLASSES = False
    MAX_SCAN_SHARE = 1.0


def ahash(img, size=12):
    g = img.convert('L').resize((size, size))
    px = list(g.getdata())
    avg = sum(px) / len(px)
    return sum(1 << i for i, p in enumerate(px) if p > avg)


def main():
    random.seed(42)
    det = YOLOWorld(os.path.join(HERE, 'yolov8x-worldv2.pt'))
    det.set_classes(PROMPTS)
    model, preprocess = clip.load(os.path.join(HERE, 'weights', 'clip', 'ViT-B-32.pt'), device='cpu')

    def embed(images):
        with torch.no_grad():
            f = model.encode_image(torch.stack([preprocess(i) for i in images]))
        return f / f.norm(dim=-1, keepdim=True)

    refs = embed([Image.open(os.path.join(REF, c + '.jpg')).convert('RGB') for c in NAMES])

    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    report = []
    for cid, cls in enumerate(NAMES):
        folder = os.path.join(SRC, cls)
        kept, hashes = [], []
        for name in sorted(os.listdir(folder)):
            path = os.path.join(folder, name)
            try:
                img = Image.open(path).convert('RGB')
            except Exception:
                report.append((cls, name, 'rejected', 'unreadable', '')); continue
            W, H = img.size
            h = ahash(img)
            if any(bin(h ^ o).count('1') <= 6 for o in hashes):
                report.append((cls, name, 'rejected', 'duplicate', '')); continue
            r = det.predict(path, imgsz=640, conf=0.03, verbose=False)[0]
            order = r.boxes.conf.argsort(descending=True)[:15].tolist()
            cands = [r.boxes.xyxy[i].tolist() for i in order]
            cands = [b for b in cands if (b[2] - b[0]) * (b[3] - b[1]) >= 0.005 * W * H] + [[0, 0, W, H]]
            sims = embed([img.crop((int(b[0]), int(b[1]), int(b[2]), int(b[3]))) for b in cands]) @ refs.T
            own = sims[:, cid]
            best_sim = float(own.max())
            near = [i for i in range(len(cands)) if float(own[i]) >= best_sim - NEAR_BEST]
            pick = max(near, key=lambda i: (cands[i][2] - cands[i][0]) * (cands[i][3] - cands[i][1]))
            if SET == 'artifacts' and len(cands) > 1:
                # Artifacts (an obelisk in a square, a head in a cistern) are small in the photo and the whole
                # photo always looks similar. Use the detector's best box unless the whole photo is clearly
                # better (the object fills the frame).
                full = len(cands) - 1
                det_best = max(range(full), key=lambda i: float(own[i]))
                det_near = [i for i in range(full) if float(own[i]) >= float(own[det_best]) - NEAR_BEST]
                det_pick = max(det_near, key=lambda i: (cands[i][2] - cands[i][0]) * (cands[i][3] - cands[i][1]))
                pick = full if float(own[full]) > float(own[det_pick]) + 0.04 else det_pick
            x1, y1, x2, y2 = cands[pick]
            sim = float(own[pick])
            if sim < MIN_SIM:
                report.append((cls, name, 'rejected', 'not similar enough to the painting', f'{sim:.3f}')); continue
            if CHECK_OTHER_CLASSES and int(sims[pick].argmax()) != cid:
                report.append((cls, name, 'rejected', f'looks more like {NAMES[int(sims[pick].argmax())]}', f'{sim:.3f}')); continue
            area = (x2 - x1) * (y2 - y1) / (W * H)
            hashes.append(h)
            kept.append((name, (x1, y1, x2, y2), W, H, area, sim))
        scans = [k for k in kept if k[4] > SCAN_AREA]
        rooms = [k for k in kept if k[4] <= SCAN_AREA]
        max_scans = len(scans) if MAX_SCAN_SHARE >= 1 else int(MAX_SCAN_SHARE * len(rooms) / (1 - MAX_SCAN_SHARE))
        random.shuffle(scans)
        for k in scans[max_scans:]:
            report.append((cls, k[0], 'rejected', 'too many flat scans', f'{k[5]:.3f}'))
        final = rooms + scans[:max_scans]
        os.makedirs(os.path.join(OUT, cls, 'images'), exist_ok=True)
        os.makedirs(os.path.join(OUT, cls, 'labels'), exist_ok=True)
        for name, (x1, y1, x2, y2), W, H, area, sim in final:
            shutil.copy2(os.path.join(folder, name), os.path.join(OUT, cls, 'images', name))
            with open(os.path.join(OUT, cls, 'labels', os.path.splitext(name)[0] + '.txt'), 'w') as f:
                f.write(f'{cid} {(x1 + x2) / 2 / W:.6f} {(y1 + y2) / 2 / H:.6f} {(x2 - x1) / W:.6f} {(y2 - y1) / H:.6f}\n')
            report.append((cls, name, 'kept', 'scan' if area > SCAN_AREA else 'in a room', f'{sim:.3f}'))
        print(f'{cls}: kept {len(final)} ({len(rooms)} in a room, {min(len(scans), max_scans)} scans)', flush=True)
    with open(os.path.join(OUT, 'prelabel_report.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['class', 'file', 'result', 'reason', 'similarity'])
        w.writerows(report)


if __name__ == '__main__':
    main()
