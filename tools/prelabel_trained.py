"""Draft boxes for the accepted Commons photos, using the trained Turkish YOLO model (inference only, no training).

Each photo's monument is known from its folder, so the class always comes from the folder.
The model only proposes where the box goes:
- 'match': the best box the model gave to the folder's monument.
- 'other_class': the model saw the monument as a different class; its best box is used and flagged.
- 'no_box': nothing found; needs a box drawn by hand.
Writes one YOLO label file per photo next to it, plus prelabel_report.csv. Every box must be checked.

Usage: tools/.venv/Scripts/python.exe prelabel_trained.py
"""
import csv
import os

from ultralytics import YOLO

SRC = r'C:\senior project\data_raw\commons_istanbul_accepted'
MODEL = r'C:\senior project\models\istanbul_yolov8s_best.pt'

model = YOLO(MODEL)
class_ids = {name: cid for cid, name in model.names.items()}
report = []
for cls in sorted(class_ids):
    folder = os.path.join(SRC, cls)
    if not os.path.isdir(folder):
        continue
    cid = class_ids[cls]
    for name in sorted(n for n in os.listdir(folder) if n.lower().endswith('.jpg')):
        r = model.predict(os.path.join(folder, name), imgsz=640, conf=0.05, verbose=False)[0]
        label_path = os.path.join(folder, os.path.splitext(name)[0] + '.txt')
        boxes = list(zip(r.boxes.cls.tolist(), r.boxes.conf.tolist(), r.boxes.xywhn.tolist()))
        same = [b for b in boxes if int(b[0]) == cid]
        if same:
            status, chosen = 'match', max(same, key=lambda b: b[1])
        elif boxes:
            status, chosen = 'other_class', max(boxes, key=lambda b: b[1])
        else:
            status, chosen = 'no_box', None
        if chosen:
            x, y, w, h = chosen[2]
            with open(label_path, 'w') as f:
                f.write(f'{cid} {x:.6f} {y:.6f} {w:.6f} {h:.6f}\n')
        elif os.path.exists(label_path):
            os.remove(label_path)
        report.append({'file': f'{cls}/{name}', 'status': status,
                       'model_class': model.names[int(chosen[0])] if chosen else '',
                       'confidence': f'{chosen[1]:.2f}' if chosen else ''})
    print(f'{cls}: done', flush=True)

with open(os.path.join(SRC, 'prelabel_report.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['file', 'status', 'model_class', 'confidence'])
    w.writeheader()
    w.writerows(report)
for s in ('match', 'other_class', 'no_box'):
    print(f'{s}: {sum(1 for r in report if r["status"] == s)}')
