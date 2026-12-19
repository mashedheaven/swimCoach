# 🏊‍♂️ SwimSensei

**SwimSensei** is an AI-powered swim coach. Upload a short video of yourself swimming and it will:

- recognise the stroke (freestyle, breaststroke, butterfly) with a **VideoMAE video transformer** pre-trained on Kinetics-400 that watches the motion from any camera angle (v3, 87% on never-seen videos), alongside a CLIP frame classifier (v2) and the report's **5-model pose ensemble** (GB, SVM, RF, 1-D CNN, TCN; v1)
- learn from you: confirm or correct the stroke and the clip is re-analysed; your label becomes training data
- measure your **joint angles** (elbow, shoulder, hip, knee, head, trunk tilt) with MediaPipe Pose and compare them with **expert reference ranges**
- compute **stroke rate** and **rhythm consistency** from the wrist trajectory
- flag frames whose posture is unlike the experts' with an **unsupervised Isolation Forest**
- give a 0–100 **score**, a skill level, **prioritised coaching cues**, **annotated frames** and **targeted drills**
- track your **progress** over time (per user, with login)
- run on **iPhone, Android, Apple Watch and Wear OS**: native phone apps for recording and reviewing swims, and watch apps that record pool swims (laps, strokes, heart rate, stroke style) and show today's focus on your wrist. See **[mobile/README.md](mobile/README.md)**
- read the **stroke from the watch's own motion** (accelerometer + gyroscope): a second-by-second stroke timeline and stroke rate for every watch swim, combined with the video's stroke classifier when a video was filmed during the swim (94% per second on unseen swimmers)

MTech-AIS Pattern Recognition Systems practice module, Group 2 (Jan 2025 cohort), NUS-ISS.
For how each part works and why, see **[docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md)**.

---

## Repository layout

| Path | What it is |
|---|---|
| `backend/` | Flask API (`main.py`, `api/endpoints.py`), SQLite DB (`db/`), analysis services (`services/swimcoach.py`, `services/classifier.py`) |
| `web-client/` | React + Vite + TypeScript + Tailwind front end |
| `mobile/ios/` | SwiftUI iPhone app + Apple Watch app (HealthKit pool swims), XcodeGen project |
| `mobile/android/` | Kotlin/Compose Android app + Wear OS app (Health Services pool swims), Gradle project |
| `sensing/` | MediaPipe pose extractor, the biomechanics module (angles, rhythm, expert comparison, coaching rules), the video stroke classifiers and the wrist-motion stroke model (`wrist_motion.py`) |
| `models/` | Trained models (`GB/SVM/RF_model.pkl`, `CNN/TCN_model.h5`, `scaler.pkl`, `label_encoder.pkl`), temporal aggregator, profile builder, evaluation script |
| `data/datasets/` | Training data: keypoint CSVs, temporal-feature CSV, frames, sample videos |
| `training models/` | Original offline pipeline (download → frames → QC → pose → temporal aggregation → train all models) |
| `supporting-files/` | Drill videos, test videos, Postman collection, preprocessing scripts |

> The classifier heads `models/stroke_video_v3.json` and `models/stroke_clip_v2.json` are committed; the VideoMAE (~350 MB) and CLIP (~600 MB) weights download from Hugging Face on the first analysis.
> Stroke accuracy on never-seen videos (leave-one-video-out): **87%** (27/31, all 12 test clips) for v3, 59% for v2, 18% for the original v1. The report's 98% is window-level on a random split, which leaks frames of the same video into the test set.
> Model files (`*.pkl`, `*.h5`) and videos are git-ignored. Put the trained models in `models/` (the backend also accepts `models/pretrained-models/` or `SWIMSENSEI_MODEL_DIR`).

---

## Quick start (macOS / Linux)

Prerequisites: **Python 3.11** (TensorFlow 2.15 and MediaPipe need it) and **Node.js ≥ 20**.

```bash
./run_local.sh
```

The script creates `backend/venv`, installs the requirements, initialises the database, builds the expert reference profiles, starts the API on **:5001** and the web app on **:5173**.

Demo login: `test@example.com` / `Test1234`, or create your own account.

## Manual run

```bash
# backend
python3.11 -m venv backend/venv
backend/venv/bin/pip install -r backend/requirements.txt
backend/venv/bin/pip uninstall -y jax jaxlib          # mediapipe's jax breaks TF 2.15 imports
backend/venv/bin/python backend/db/setup_db.py        # creates the demo user
backend/venv/bin/python models/build_reference_profiles.py
cd backend && venv/bin/python main.py                 # http://localhost:5001
```

```bash
# frontend (second terminal)
cd web-client
npm install
npm run dev                                           # http://localhost:5173 (proxies /api → :5001)
```

## Recording tips

Side-on view (pool deck or underwater), whole body in frame, steady camera, good light, one swimmer, 10–60 s of continuous swimming. Only the first 60 s are analysed. Analysis takes roughly 1 s per second of video on a laptop CPU.

## Useful scripts

```bash
backend/venv/bin/python models/build_reference_profiles.py   # rebuild expert ranges + anomaly models
backend/venv/bin/python models/train_stroke_video.py --cv    # retrain v3 stroke classifier (+ user-confirmed uploads), with held-out estimate
backend/venv/bin/python models/train_stroke_clip.py --cv     # retrain v2 (CLIP frames)
backend/venv/bin/pip install yt-dlp && backend/venv/bin/yt-dlp -o "data/datasets/youtube/yt_%(id)s.mp4" <url>   # add videos (rename with the stroke in the file name)
backend/venv/bin/python models/evaluate_on_test_videos.py    # v1 pose ensemble: video-level accuracy on the test clips
backend/venv/bin/python -I models/train_stroke_wrist.py      # wrist-motion stroke model, 5-fold CV by swimmer (needs the dataset, see docs/HOW_IT_WORKS.md)
backend/venv/bin/python -I models/demo_watch_replay.py setup # replay dataset swims + videos through the API, as a watch would (cleanup: … cleanup)
```

## API

Phones and watches: `POST /api/device/code` → `POST /api/device/link` (signed in) → `POST /api/device/token` (watch pairing) · `GET/DELETE /api/devices` · `DELETE /api/device` (a watch unlinks itself) · `POST/GET /api/swim_sessions` (optional wrist `motion` → stroke timeline + stroke rate) · `DELETE /api/swim_sessions/<id>` · `GET /api/watch/summary`. `POST /api/analyze` accepts an optional `recorded_at` so a video can be combined with the watch swim it was filmed during.

`POST /api/signup` · `POST /api/login` · `GET /api/me` · `POST /api/analyze` (async) → `GET /api/jobs/<id>` · `POST /api/analysis/<id>/stroke` (confirm/correct, re-analyses) · `POST /api/upload` (sync) · `GET /api/videos` · `GET /api/analysis/<id>` · `DELETE /api/videos/<id>` · `GET /api/get_drills` · `POST /api/complete_drill` · `GET /api/models` · `GET /api/health`

All endpoints except signup/login/health/models need `Authorization: Bearer <token>` (returned by login).

---

Copyright © 2025 MTech-AIS Part-time (Jan 2025) – Group 2, NUS-ISS
