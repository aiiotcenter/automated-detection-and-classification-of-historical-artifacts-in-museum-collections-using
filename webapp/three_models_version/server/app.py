"""Local engine for the artifact-detection web app.

Runs the trained best.pt files (YOLO26s, RetinaNet, SSD300) for Edata, Tdata and Pdata on this computer's GPU.
Expected layout (the same as Google Drive):
    C:/senior project/<Dataset>/data/data.yaml                    class names
    C:/senior project/<Dataset>/data/test/images, test/labels     test photos for the test-set check
    C:/senior project/<Dataset>/runs/<model>/weights/best.pt      weights downloaded from Drive
    C:/senior project/<Dataset>/runs/summary.csv                  scores from Colab
Start with ../start.bat (or: uvicorn app:app --port 8000 from this folder).
"""
import csv, io, json, os, tempfile, threading, time
from pathlib import Path

import cv2
import numpy as np
import torch
import yaml
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps
from torchvision.models.detection import retinanet_resnet50_fpn, ssd300_vgg16
from torchvision.models.detection.retinanet import RetinaNetClassificationHead
from torchvision.models.detection.ssd import SSDClassificationHead
from torchvision.transforms.functional import to_tensor

ROOT = Path(os.environ.get('PROJECT_ROOT', Path(__file__).resolve().parents[2]))
DATASETS = ['Tdata', 'Pdata', 'Edata']
MODELS = {'yolo': 'yolo26s', 'retinanet': 'retinanet', 'ssd': 'ssd300'}
MODEL_LABEL = {'yolo': 'YOLO26s', 'retinanet': 'RetinaNet', 'ssd': 'SSD300'}
IMG_SIZE = 640
DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
IMAGE_EXTS = ('.jpg', '.jpeg', '.png', '.bmp', '.webp')

app = FastAPI(title='Artifact detection')
_cache, _lock = {}, threading.Lock()


def class_names(ds):
    f = ROOT / ds / 'data' / 'data.yaml'
    if not f.exists():
        return []
    return list(yaml.safe_load(f.read_text(encoding='utf-8'))['names'])


def weights_path(ds, m):
    return ROOT / ds / 'runs' / MODELS[m] / 'weights' / 'best.pt'


def build_tv(kind, nc):
    """Same architecture as the Colab notebook, without downloading COCO weights (best.pt replaces them)."""
    if kind == 'retinanet':
        model = retinanet_resnet50_fpn(weights=None, weights_backbone=None, min_size=IMG_SIZE, max_size=IMG_SIZE)
        old = model.head.classification_head
        model.head.classification_head = RetinaNetClassificationHead(256, old.num_anchors, nc + 1)
    else:
        model = ssd300_vgg16(weights=None, weights_backbone=None)
        in_ch = [c.in_channels for c in model.head.classification_head.module_list]
        model.head.classification_head = SSDClassificationHead(in_ch, model.anchor_generator.num_anchors_per_location(), nc + 1)
    return model


def get_detector(ds, m):
    """Load a model once and keep it in memory. Returns detect(pil_image, conf) -> [(box, class_name, score)]."""
    key = (ds, m)
    with _lock:
        if key in _cache:
            return _cache[key]
        path, names = weights_path(ds, m), class_names(ds)
        if not path.exists():
            raise HTTPException(404, f'No weights for {MODEL_LABEL[m]} on {ds}. Put best.pt at {path}.')
        if m == 'yolo':
            from ultralytics import YOLO
            y = YOLO(str(path))

            def detect(img, conf):
                r = y.predict(img, imgsz=IMG_SIZE, conf=conf, verbose=False, device=0 if DEVICE.type == 'cuda' else 'cpu')[0]
                return [(b, r.names[int(k)], s) for b, k, s in
                        zip(r.boxes.xyxy.tolist(), r.boxes.cls.tolist(), r.boxes.conf.tolist())]
        else:
            model = build_tv(m, len(names))
            model.load_state_dict(torch.load(path, map_location='cpu'))
            model.to(DEVICE).eval()

            def detect(img, conf):
                with torch.no_grad():
                    o = model([to_tensor(img).to(DEVICE)])[0]
                return [(b, names[k - 1], s) for b, k, s in
                        zip(o['boxes'].cpu().tolist(), o['labels'].cpu().tolist(), o['scores'].cpu().tolist()) if s >= conf]
        _cache[key] = detect
        return detect


def run(ds, m, img, conf):
    detect = get_detector(ds, m)
    if DEVICE.type == 'cuda':
        torch.cuda.synchronize()
    t = time.perf_counter()
    dets = detect(img, conf)
    if DEVICE.type == 'cuda':
        torch.cuda.synchronize()
    ms = (time.perf_counter() - t) * 1000
    dets = sorted(dets, key=lambda d: -d[2])
    return {'ms': round(ms, 1), 'detections': [{'box': [round(v, 1) for v in b], 'cls': c, 'score': round(float(s), 3)}
                                               for b, c, s in dets]}


def run_auto(m, img, conf):
    """The photo's collection is not known, so try this model with every collection's weights and keep the
    collection whose model is most confident. Each collection's model only knows its own 5 artifacts."""
    best, total_ms, tried = None, 0.0, []
    for ds in DATASETS:
        if not weights_path(ds, m).exists():
            continue
        r = run(ds, m, img, conf)
        total_ms += r['ms']; tried.append(ds)
        top = r['detections'][0]['score'] if r['detections'] else 0.0
        if best is None or top > best[0]:
            best = (top, ds, r)
    if best is None:
        raise HTTPException(404, f'No weights for {MODEL_LABEL[m]} in any collection yet.')
    top, ds, r = best
    return {**r, 'ms': round(total_ms, 1), 'collection': ds if top > 0 else None, 'tried': tried}


def detect_one(ds, m, img, conf):
    if ds == 'auto':
        return run_auto(m, img, conf)
    return {**run(ds, m, img, conf), 'collection': ds}


def check_inputs(ds, models):
    if ds != 'auto' and ds not in DATASETS:
        raise HTTPException(400, f'Unknown dataset {ds}. Use one of {DATASETS}.')
    ms = [m for m in models.split(',') if m]
    bad = [m for m in ms if m not in MODELS]
    if not ms or bad:
        raise HTTPException(400, f'Choose models from {list(MODELS)}.')
    return ms


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union else 0.0


def read_csv(path):
    if not path.exists():
        return None
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


@app.get('/api/status')
def status():
    out = []
    for ds in DATASETS:
        test_dir = ROOT / ds / 'data' / 'test' / 'images'
        out.append({
            'name': ds,
            'classes': class_names(ds),
            'models': {m: weights_path(ds, m).exists() for m in MODELS},
            'test_photos': len([f for f in os.listdir(test_dir) if f.lower().endswith(IMAGE_EXTS)]) if test_dir.exists() else 0,
            'has_summary': (ROOT / ds / 'runs' / 'summary.csv').exists(),
        })
    return {'device': torch.cuda.get_device_name(0) if DEVICE.type == 'cuda' else 'CPU',
            'model_labels': MODEL_LABEL, 'datasets': out}


@app.post('/api/detect')
async def detect_image(file: UploadFile = File(...), dataset: str = Form('auto'), models: str = Form(...),
                       conf: float = Form(0.25)):
    ms = check_inputs(dataset, models)
    try:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(await file.read()))).convert('RGB')
    except Exception:
        raise HTTPException(400, 'This file is not an image the app can read. Use JPG, PNG or WebP.')
    return {'width': img.width, 'height': img.height, 'results': {m: detect_one(dataset, m, img, conf) for m in ms}}


@app.post('/api/detect-video')
async def detect_video(file: UploadFile = File(...), dataset: str = Form('auto'), models: str = Form(...),
                       conf: float = Form(0.25), fps: float = Form(5.0)):
    """Samples the video at `fps` frames per second. Streams one JSON line per sampled frame, so the page can show progress."""
    ms = check_inputs(dataset, models)
    for m in ms:
        for ds in (DATASETS if dataset == 'auto' else [dataset]):
            if weights_path(ds, m).exists():
                get_detector(ds, m)
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=Path(file.filename or 'v.mp4').suffix)
    tmp.write(await file.read()); tmp.close()

    def frames():
        cap = cv2.VideoCapture(tmp.name)
        try:
            if not cap.isOpened():
                yield json.dumps({'error': 'This video cannot be read. Use MP4, MOV, AVI or MKV.'}) + '\n'; return
            src_fps = cap.get(cv2.CAP_PROP_FPS) or 25
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
            step = max(1, round(src_fps / fps))
            yield json.dumps({'width': int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), 'height': int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                              'frames': total, 'fps': src_fps}) + '\n'
            i = 0
            while True:
                ok = cap.grab()
                if not ok:
                    break
                if i % step == 0:
                    ok, frame = cap.retrieve()
                    if ok:
                        img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                        yield json.dumps({'t': round(i / src_fps, 3), 'frame': i,
                                          'results': {m: detect_one(dataset, m, img, conf) for m in ms}}) + '\n'
                i += 1
            yield json.dumps({'done': True}) + '\n'
        finally:
            cap.release(); os.unlink(tmp.name)
    return StreamingResponse(frames(), media_type='application/x-ndjson')


@app.get('/api/testset/{dataset}')
def testset(dataset: str, models: str = 'yolo', conf: float = 0.25):
    """Runs one collection's test photos with that collection's models. Same rule as the notebook: a photo is correct if every true box is found with the right class and IoU >= 0.5."""
    if dataset not in DATASETS:
        raise HTTPException(400, f'Unknown dataset {dataset}.')
    ms = check_inputs(dataset, models)
    names = class_names(dataset)
    img_dir, lab_dir = ROOT / dataset / 'data' / 'test' / 'images', ROOT / dataset / 'data' / 'test' / 'labels'
    if not img_dir.exists():
        raise HTTPException(404, f'No test photos found at {img_dir}.')
    files = sorted(f for f in os.listdir(img_dir) if f.lower().endswith(IMAGE_EXTS))
    for m in ms:
        get_detector(dataset, m)

    def rows():
        yield json.dumps({'total': len(files)}) + '\n'
        for name in files:
            img = Image.open(img_dir / name).convert('RGB')
            W, H = img.size
            gts = []
            lab = lab_dir / (Path(name).stem + '.txt')
            if lab.exists():
                for line in lab.read_text().splitlines():
                    p = line.split()
                    if len(p) >= 5:
                        cx, cy, bw, bh = map(float, p[1:5])
                        gts.append({'cls': names[int(p[0])],
                                    'box': [(cx - bw / 2) * W, (cy - bh / 2) * H, (cx + bw / 2) * W, (cy + bh / 2) * H]})
            row = {'photo': name, 'width': W, 'height': H, 'truth': gts, 'results': {}}
            for m in ms:
                r = run(dataset, m, img, conf)
                dets = r['detections']
                ok = bool(gts) and all(any(d['cls'] == g['cls'] and iou(d['box'], g['box']) >= 0.5 for d in dets) for g in gts)
                if ok:
                    verdict = 'correct'
                elif not dets:
                    verdict = 'nothing detected'
                else:
                    same = [d for d in dets if gts and d['cls'] == gts[0]['cls']]
                    verdict = ('box off target' if same else 'wrong class')
                r['verdict'] = verdict
                row['results'][m] = r
            yield json.dumps(row) + '\n'
    return StreamingResponse(rows(), media_type='application/x-ndjson')


@app.get('/api/testset/{dataset}/image/{name}')
def testset_image(dataset: str, name: str):
    if dataset not in DATASETS or '/' in name or '\\' in name or '..' in name:
        raise HTTPException(400, 'Bad request.')
    f = ROOT / dataset / 'data' / 'test' / 'images' / name
    if not f.exists():
        raise HTTPException(404, 'Photo not found.')
    return FileResponse(f)


@app.get('/api/results/{dataset}')
def results(dataset: str):
    if dataset not in DATASETS:
        raise HTTPException(400, f'Unknown dataset {dataset}.')
    runs = ROOT / dataset / 'runs'
    return {'summary': read_csv(runs / 'summary.csv'), 'test_check': read_csv(runs / 'test_photo_check.csv'),
            'classes': class_names(dataset)}


# The built page (frontend/dist) is served from the same address, so one command runs everything.
DIST = Path(__file__).resolve().parents[1] / 'frontend' / 'dist'
if DIST.exists():
    app.mount('/', StaticFiles(directory=DIST, html=True), name='site')
