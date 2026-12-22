# Automated Object Detection for Historical Artifacts

> **Capstone Project I (first capstone).** Senior graduation project.
>
> Utilizes the YOLO (You Only Look Once) real-time object detection architecture to rapidly locate, identify, and classify historical objects within physical galleries or digital archives.

![Home page of the web app](screenshots/website/01_home.png)

## Introduction

Museums hold thousands of objects, and identifying them in photos still mostly depends on a person who already knows the collection. This project asks whether a computer can do that job. You give it a photo or video of a famous artifact, and it should find the object and name it.

The project fine-tunes three object detectors on three artifact collections and compares them:

| Detector | Type | Starting weights |
|---|---|---|
| **YOLO26s** (Ultralytics) | one-stage, anchor-free | COCO-pretrained `yolo26s.pt` |
| **RetinaNet** (torchvision, ResNet-50 FPN) | one-stage, focal loss | COCO-pretrained |
| **SSD300** (torchvision, VGG16) | one-stage, single-shot | COCO-pretrained |

All three use **transfer learning**. They start from COCO weights, get a new 5-class head, and are trained on each collection separately. That gives **9 trained models** in total. For each model we keep the epoch with the best validation score.

A local web app built with FastAPI and React lets anyone upload a photo or video and see the detections, with no Colab or code needed.

## Demo video

▶ **[Watch the senior project test video](https://github.com/VALUESEAT/Automated-object-detection-for-historical-artifacts/releases/download/v1.0/senior_project_test_video.mp4)**

## The three collections

| Collection | Classes | Train / Val / Test images |
|---|---|---|
| **Egyptian artifacts** (Edata) | Golden Mask of Tutankhamun, Mummy of Ramses II, Narmer Palette, Sphinx, The Solar Boat of Khufu | 1832 / 526 / 264 |
| **Turkish artifacts** (Tdata) | Ishtar Gate Panel, Deesis Mosaic, Zoe Mosaic, Obelisk of Theodosius, Medusa Head | 673 / 192 / 95 |
| **Paintings** (Pdata) | Mona Lisa, Starry Night, Night Watch, Last Supper, Birth of Venus | 275 / 78 / 37 |

Sources:
- **Egyptian:** Roboflow Universe (*Egyptian Artifacts*, CC BY 4.0).
- **Turkish and Paintings:** openly licensed photos from Wikimedia Commons and Openverse. They were pre-labelled with an open-vocabulary detector and then checked by hand. Licence logs are in `results/<collection>/licence_log.csv`.
- **Splits:** images were split by source photo, so near-identical copies of one photo never end up in both training and testing.

## Results (test set, mAP50-95)

| Collection | YOLO26s | RetinaNet | SSD300 |
|---|---|---|---|
| Egyptian artifacts | **0.832** | 0.783 | 0.686 |
| Turkish artifacts | **0.818** | 0.746 | 0.654 |
| Paintings | **0.873** | 0.856 | 0.834 |

YOLO26s scored highest on every collection, so the web app uses it by default. Full numbers, including mAP50, precision, recall, best epoch and per-class scores, are in `results/<collection>/summary.csv`. Training curves and confusion matrices are next to them.

## Screenshots

### Web app

| Home page | Scroll overview |
|---|---|
| ![](screenshots/website/01_home.png) | ![](screenshots/website/02_scroll_overview.jpg) |

**History page.** Each collection's test photos are checked by the detectors trained on it.

![](screenshots/website/03_history_summary.png)

### Detections (YOLO26s vs RetinaNet vs SSD300)

![Golden Mask](screenshots/detections/1_golden_mask.png)
![Sphinx](screenshots/detections/2_sphinx.png)
![Medusa](screenshots/detections/3_medusa.png)
![Mona Lisa](screenshots/detections/4_mona_lisa.png)
![Night Watch](screenshots/detections/5_night_watch.png)

### Scores page

![Egyptian test scores](screenshots/scores/egyptian_test.png)
![Turkish test scores](screenshots/scores/turkish_test.png)
![Paintings test scores](screenshots/scores/paintings_test.png)

The validation-set versions are in [`screenshots/scores/`](screenshots/scores).

## Repository layout

```
notebook/                 Google Colab notebook that trains and evaluates all 3 models on all 3 collections
webapp/
  server/app.py           FastAPI engine (YOLO26s, picks the most confident collection)
  frontend/               React + Vite user interface
  three_models_version/   earlier version that runs all three detectors side by side (History + Scores pages)
  demo/dupe_check.py      makes sure new test photos are not duplicates of training images
  start.bat               one-click start on Windows
tools/                    dataset collection, pre-labelling and review scripts
results/<collection>/     data.yaml, summary.csv, per-epoch logs, curves, confusion matrices, licence logs
screenshots/              web app, detection and score screenshots
```

## Running it

**Trained weights and datasets are not included in this repository.** To run the app, train your own models with the notebook and place the weights here:

```
<project>/Edata/runs/yolo26s/weights/best.pt
<project>/Tdata/runs/yolo26s/weights/best.pt
<project>/Pdata/runs/yolo26s/weights/best.pt
<project>/<collection>/data/data.yaml
```

Then:

```bash
pip install -r requirements.txt
cd webapp/frontend && npm install && npm run build && cd ..
# Windows: start.bat   |   any OS:
cd server && uvicorn app:app --port 8000
```

Open http://127.0.0.1:8000. You can set `PROJECT_ROOT` if your weights live somewhere else.

## Training

Open `notebook/senior_project_all_models.ipynb` in Google Colab with a GPU runtime. The first cell installs everything. The notebook then trains YOLO26s, RetinaNet and SSD300 on each collection and writes a `summary.csv` with the scores on the validation and test sets.

## Credits

- Egyptian Artifacts dataset: Roboflow Universe, CC BY 4.0.
- Turkish artifact and painting photos: Wikimedia Commons and Openverse contributors (see licence logs).
- Background art in the web app: Cabanel's *The Fallen Angel* and Giordano's *The Fall of the Rebel Angels* (public domain), plus coin photos on Wikimedia Commons (see `tools/background_art_credits.json`).
- Test photo credits: `webapp/demo/credits.json`.
