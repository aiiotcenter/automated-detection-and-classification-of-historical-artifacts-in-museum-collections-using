"""Local engine for the artifact-detection web app.

Finds the artifact in a photo or video. One detector was trained per collection (Egyptian artifacts, Turkish
artifacts, paintings); the engine tries all three and keeps the collection whose detector is most confident.
Files used, under the project folder:
    <Dataset>/data/data.yaml                  artifact names
    <Dataset>/runs/yolo26s/weights/best.pt    trained weights
Start with ../start.bat (or: uvicorn app:app --port 8000 from this folder).
The earlier version with three models, History and Scores is in ../backup_three_models.
"""
import io, json, os, tempfile, threading
from pathlib import Path

import cv2
import torch
import yaml
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps
from ultralytics import YOLO

ROOT = Path(os.environ.get('PROJECT_ROOT', Path(__file__).resolve().parents[2]))
COLLECTIONS = ['Tdata', 'Pdata', 'Edata']
IMG_SIZE = 640
CONF = 0.25          # same minimum confidence as the Colab notebook
VIDEO_FPS = 5        # video frames analysed per second
DEVICE = 0 if torch.cuda.is_available() else 'cpu'

app = FastAPI(title='Artifact detection')
_cache, _lock = {}, threading.Lock()


def class_names(c):
    f = ROOT / c / 'data' / 'data.yaml'
    return list(yaml.safe_load(f.read_text(encoding='utf-8'))['names']) if f.exists() else []


def weights(c):
    return ROOT / c / 'runs' / 'yolo26s' / 'weights' / 'best.pt'


def find(img):
    """Best collection and its detections for one image. Runs are serialised: one GPU, one model call at a time."""
    best = {'collection': None, 'detections': []}
    with _lock:
        for c in COLLECTIONS:
            if c not in _cache:
                if not weights(c).exists():
                    continue
                _cache[c] = YOLO(str(weights(c)))
            r = _cache[c].predict(img, imgsz=IMG_SIZE, conf=CONF, verbose=False, device=DEVICE)[0]
            dets = sorted(({'box': [round(v, 1) for v in b], 'cls': r.names[int(k)], 'score': round(float(s), 3)}
                           for b, k, s in zip(r.boxes.xyxy.tolist(), r.boxes.cls.tolist(), r.boxes.conf.tolist())),
                          key=lambda d: -d['score'])
            if dets and (not best['detections'] or dets[0]['score'] > best['detections'][0]['score']):
                best = {'collection': c, 'detections': dets}
    if not _cache:
        raise HTTPException(503, 'The detector files are missing, so photos cannot be tested.')
    return best


@app.get('/api/status')
def status():
    return {'ready': any(weights(c).exists() for c in COLLECTIONS),
            'collections': [{'name': c, 'classes': class_names(c)} for c in COLLECTIONS]}


@app.post('/api/detect')
def detect_image(file: UploadFile = File(...)):
    try:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(file.file.read()))).convert('RGB')
    except Exception:
        raise HTTPException(400, 'This file is not an image the app can read. Use JPG, PNG or WebP.')
    return {'width': img.width, 'height': img.height, **find(img)}


@app.post('/api/detect-video')
def detect_video(file: UploadFile = File(...)):
    """Streams one JSON line per analysed frame, so the page can show progress."""
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=Path(file.filename or 'v.mp4').suffix)
    tmp.write(file.file.read()); tmp.close()

    def frames():
        cap = cv2.VideoCapture(tmp.name)
        try:
            if not cap.isOpened():
                yield json.dumps({'error': 'This video cannot be read. Use MP4, MOV, AVI or MKV.'}) + '\n'; return
            src_fps = cap.get(cv2.CAP_PROP_FPS) or 25
            step = max(1, round(src_fps / VIDEO_FPS))
            yield json.dumps({'width': int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), 'height': int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                              'frames': int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0}) + '\n'
            i = 0
            while cap.grab():
                if i % step == 0:
                    ok, frame = cap.retrieve()
                    if ok:
                        img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                        yield json.dumps({'t': round(i / src_fps, 3), 'frame': i, **find(img)}) + '\n'
                i += 1
            yield json.dumps({'done': True}) + '\n'
        finally:
            cap.release(); os.unlink(tmp.name)
    return StreamingResponse(frames(), media_type='application/x-ndjson')


# The built page (frontend/dist) is served from the same address, so one command runs everything.
DIST = Path(__file__).resolve().parents[1] / 'frontend' / 'dist'
if DIST.exists():
    app.mount('/', StaticFiles(directory=DIST, html=True), name='site')
