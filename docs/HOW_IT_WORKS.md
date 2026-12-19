# How SwimSensei works

This document explains the app end to end: what happens to a video, why each step exists, how every model works, how the score is computed, and where the limits are. File references point to the code that implements each step.

---

## 1. The big picture

```
 phone video
     │
     ▼
 ① Frame sampling @10 fps + quality gate ──────── OpenCV            backend/services/swimcoach.py  sample_frames / summarise_quality
     │  (blur, brightness, contrast; CLAHE on murky frames)          backend/services/sensing/clahe.py
     ▼
 ② Pose estimation: 33 landmarks / frame ──────── MediaPipe Pose    sensing/pose_extractor.py
     │
     ├──────────────────────────────┐
     ▼                              ▼
 ③ Temporal features             ⑤ Biomechanics (camera-facing side)        sensing/biomechanics.py
    1.5 s windows, 67 % overlap      elbow/shoulder/hip/knee/head angles,
    mean/std/min/max/IQR             trunk tilt, stroke rate, rhythm
    → 660 numbers / window           → compared with expert ranges
     │                              │
     ▼                              ▼
 ④ Stroke classification         ⑥ Anomaly detection                        models/anomaly_models.pkl
    v3: VideoMAE clips → 2 heads     Isolation Forest per stroke
    v2: CLIP frames → probe (shown)  (trained on expert frames)
    v1: GB+SVM+RF+CNN+TCN (shown)
     │                              │
     └──────────────┬───────────────┘
                    ▼
 ⑦ Feedback engine: score 0–100, skill level, prioritised cues,
    drill recommendations, annotated frames, timeline               swimcoach.py analyze / render_frames / recommend_drills
                    ▼
 React app: analysis report, progress charts, drills                web-client/src/pages/*
```

**Why this design?** Swimming technique is about how the body moves, not what the pool looks like. Reducing each frame to a skeleton first throws away water, lighting and background, which are the things that confuse image models. Everything downstream works on compact, explainable numbers. This also makes the classical models (Gradient Boosting, SVM) competitive with deep nets on a small dataset, which the report's experiments confirmed.

---

## 2. Step by step

### ① Frame sampling and quality gate
- The video is read with OpenCV and sampled at **10 fps**, the same rate the training frames were extracted at. Matching the training sampling rate matters: the window statistics (std, min, max) change with the frame rate. The original backend used 5 fps, so its features didn't match the training distribution.
- Every sampled frame gets three cheap quality measures:
  - **Sharpness**: variance of the Laplacian (low = blurry).
  - **Brightness**: mean grey level.
  - **Contrast**: grey-level standard deviation.
- Frames with low contrast (murky water, haze) are enhanced with **CLAHE** (Contrast-Limited Adaptive Histogram Equalisation) on the L channel of LAB colour space before pose detection. CLAHE boosts local contrast without blowing out highlights, the standard fix for underwater footage.
- Only the first 60 s are analysed, to keep processing time bounded.
- If fewer than one window's worth of frames contain a person, the analysis stops with concrete recording tips. This is the report's "quality assurance protocol".

### ② Pose estimation (MediaPipe BlazePose)
- MediaPipe Pose (heavy model, `model_complexity=2`, detection threshold 0.3, the same settings as training) returns **33 landmarks** per frame, each with `x, y` (normalised image coordinates), `z` (relative depth) and `visibility`.
- **Why MediaPipe?** It runs in real time on a CPU, is single-person and has the richest landmark set. The report's comparison (Table 1) shows OpenPose and YOLOv7-Pose both need a GPU for real time.
- Frames where no person is detected (splash, full submersion, out of frame) are dropped. Training did the same, because the 1.6 extractor only wrote rows for detected poses.

### ③ Temporal feature engineering (`models/temporal_aggregator.py`)
- The per-frame poses are grouped into **sliding windows of 1.5 s** (15 frames at 10 fps) with **67 % overlap** (hop of 4 frames).
- For each of the 132 per-frame numbers (33 landmarks × x, y, z, visibility) we compute **mean, standard deviation, min, max and IQR** over the window: 132 × 5 = **660 features per window**.
- **Why windows?** A single frame is ambiguous: freestyle and butterfly look alike at certain phases. A 1.5 s window covers most of a stroke cycle, so the statistics capture the motion pattern. For example, both arms move together in butterfly but alternate in freestyle.
- **Why these statistics?** They are robust, order-free summaries that tolerate the occasional missed frame and give tabular models a fixed-length input.

### ④ Stroke classification: the 5-model ensemble (`backend/services/classifier.py`)
Each window is standardised with the training `StandardScaler` and fed to all five models.

| Model | How it works | Why it's in the ensemble | Report test acc.* |
|---|---|---|---|
| **Gradient Boosting** (300 trees, depth 5, lr 0.05) | Builds shallow decision trees one after another; each new tree fixes the errors of the previous ones. | Best on engineered tabular features; gives feature importances for explanations. | 98.0 % |
| **SVM** (RBF kernel, C=5) | Maps windows into a high-dimensional space and finds the widest-margin boundary between strokes. | Strong on 660-dimensional data with few samples; very different inductive bias from trees. | 97.7 % |
| **Random Forest** (200 trees, depth 20) | Many deep trees, each trained on a bootstrap sample with random feature subsets; they vote. | Robust baseline; its errors are less correlated with GB's. | 85.1 % |
| **1-D CNN** (ResNet-style, 3 residual blocks) | Slides learned filters across the 660-feature vector; residual connections ease training. | Deep-learning view of the same data; learns feature combinations automatically. | 87.8 % |
| **TCN** (dilated causal conv, dilations 1-2-4) | Convolutions with growing dilation to capture long-range structure. | Included for completeness; training was unstable (the report explains why). | 42.9 % |

\*Measured on a random 80/20 split of windows (see §5).

**Fusion: weighted soft voting.** Each model outputs class probabilities. Model *m* gets weight `wₘ = accuracyₘ − 1/3`, its skill above random guessing for 3 classes. GB ≈ 0.65, SVM ≈ 0.64, CNN ≈ 0.54, RF ≈ 0.52, TCN ≈ 0.10, so the unstable TCN has almost no say. The weighted probabilities are then **averaged over all windows** in the clip. This is the report's "majority voting over frames" idea in soft form: one confusing phase can't flip the decision. The UI shows each model's vote, its weight, and the per-window decision strip.

**Human in the loop.** If the user picks a stroke on the upload page and it differs from the model, the biomechanics are compared against *the user's* stroke reference. Both answers are shown. When the ensemble's confidence is below 55 %, the app says so and suggests choosing the stroke.

**Explanation.** "What drove the classification" multiplies Gradient Boosting's feature importance (summed per landmark) by how far this clip's standardised features are from the training mean. That shows which landmarks the model relies on *and* where this video is unusual. It is a cheap approximation, not SHAP; the report lists SHAP/LIME as future work.

### ④c Stroke classification v3: VideoMAE motion classifier (decides the stroke) (`sensing/video_stroke.py`)
**Why.** A stroke is a *motion pattern*: arms alternating (freestyle) or together (breaststroke, butterfly), recovering under water (breaststroke) or over it (butterfly). A single frame often can't show that, which capped v2 (CLIP on single frames) at about half right on unseen videos. The bigger problem was data: 20 videos can't teach a model what a stroke looks like from every angle.

**Idea: borrow a model that has already seen thousands of swimmers.** Kinetics-400 is a public action-recognition dataset of ~300k YouTube clips. Three of its 400 classes are *swimming breast stroke*, *swimming butterfly stroke* and *swimming backstroke*, filmed from every angle in every kind of pool. **VideoMAE-base** (`MCG-NJU/videomae-base-finetuned-kinetics`, a video transformer) was pre-trained on it (masked video modelling) and fine-tuned to classify those 400 actions. We use it as a frozen feature extractor: transfer learning.

**How it works.**
- One 16-frame clip (~2.1 s at ~15 fps, the Kinetics sampling) starts every second; up to 30 clips from the analysed 60 s.
- From each clip: (1) the 3 Kinetics swim-class log-probabilities and (2) the 768-d motion embedding. A clip counts as "swimming" if its Kinetics swim probabilities sum to > 0.2; only those clips feed the embedding head.
- Two **logistic-regression heads**, trained on our labelled videos, turn each into breaststroke / butterfly / freestyle probabilities. Kinetics-400 has no front-crawl class, so the swim-score head learns that freestyle looks like "neither breaststroke nor butterfly, somewhat like backstroke". The two heads are complementary: the swim-score head was wrong mostly on our test clips, the embedding head mostly on tutorials.
- Clip probabilities are averaged over the video, then the two heads are averaged. Heads are 40 KB of JSON (`models/stroke_video_v3.json`), committed; the VideoMAE weights (~350 MB) download from Hugging Face on first use.

**Training data** (`models/train_stroke_video.py`): 32 labelled videos, 959 clips. That's the original 20, plus 11 instructional videos from the team's own source list (`data/datasets/urls.txt`, downloaded to `data/datasets/youtube/`; duplicates of videos already in the repo were skipped), plus user-confirmed uploads. Per-clip weight n_clips^−0.5, class-balanced.

**Accuracy (leave-one-video-out: every video predicted by a model that never saw it; uploads excluded because one is a copy of a test clip).**
| Classifier | Held-out videos correct |
|---|---|
| v1 pose ensemble (report models) | 2/11 test clips (18%) |
| v2 CLIP frames, 20 videos | 9/20 (45%) |
| v2 CLIP frames, 32 videos | 19/32 (59%) |
| X-CLIP zero-shot / VideoMAE zero-shot | 12/31, 13/31 |
| VideoMAE swim-score head alone | 23/31 (74%) |
| VideoMAE embedding head alone | 22/31 (71%) |
| **v3 = both VideoMAE heads** | **27/31 (87%)**: breaststroke 8/9, butterfly 9/9, freestyle 10/13; **all 12 test clips correct** |

The four misses: the two one-arm freestyle **drills** (`catch_up`, `single_arm`, not normal swimming), one talk-heavy freestyle tutorial and one breaststroke tutorial. Caveat: v3 was chosen as the best of ~15 combinations on these same 31 videos, so expect a few points lower on truly new footage. Through the live app every labelled clip is classified correctly (12/12 test clips), but that is in-sample.

**On the "98 %" figure.** The report's 98 % is *window-level accuracy on a random split*: overlapping 1.5 s windows from the same video were in both train and test. It is a real number, but it measures recognising windows of videos the model has already seen. The honest headline for an unseen video is **87 %** (v3, leave-one-video-out). Reaching ~98 % on unseen videos needs more labelled footage (hundreds of videos, more pools and camera angles); the correction loop and `train_stroke_video.py` are built to absorb it.

### ④b Stroke classification v2: CLIP vision classifier (`sensing/clip_stroke.py`; decided the stroke before v3, now shown for comparison)
**Why it was added.** On the 11 held-out test clips the v1 ensemble got **2 right** and called most clips breaststroke. Two causes:
1. **Viewpoint.** The training videos are side-on, but the test clips are filmed head-on, from overhead, underwater from the front, or with the swimmer mostly out of frame. MediaPipe then finds the body in only 0–40% of frames, and pose features (old or new) have nothing to work with.
2. **Memorised framing.** The 660 features are raw image coordinates, so the models learnt *where* each training video placed the swimmer. Their most important landmarks are eyes and heels.

**How it works.**
- Every 0.5 s a frame is encoded by **CLIP ViT-B/16** (`openai/clip-vit-base-patch16`, the model the team already used in `training models/1.4_auto_labeller_stroketype.py`) into a 512-d embedding of what is visible: arm positions, splash shape, body outline, from any angle.
- A zero-shot **swimming gate** compares each frame with prompts ("a person swimming in a pool" vs "an empty pool", "a person standing", "a title card", "a person talking") and skips non-swimming frames.
- Features = the embedding + its similarity to stroke descriptions (a zero-shot prior). A **logistic-regression probe** turns them into stroke probabilities; frame probabilities are averaged over the clip.
- Training (`models/train_stroke_clip.py`): 20 labelled videos (training tutorials, test clips, two freestyle drills) and 95 labelled photos (`data/datasets/images`, `frames`), 2,526 swimming frames. Each frame is weighted by n_frames(video)^−0.5 so short clips aren't drowned out by 400-frame tutorials. The head is 16 KB of JSON (`models/stroke_clip_v2.json`) and is committed.

**Accuracy, measured two ways.**
| | Result | What it means |
|---|---|---|
| In-sample (all 20 labelled videos, through the live app) | **20/20**, including all 12 test clips | The deployed model is right on every clip in the repo, *because they are in its training set*. |
| Leave-one-video-out (each video held out in turn) | **9/20 (45%)** | The honest estimate for a video it has never seen. v1 got 2/11 on the test clips. |

The gap shows the real limit: 20 videos can't cover every pool, camera angle and swimmer. Pose-normalised features (`sensing/stroke_features.py`, body-centred coordinates plus stroke-mechanics descriptors) reached 6/14 held out, and CLIP + pose fusion 8/20, so neither beat CLIP alone.

**Human in the loop, which is how it keeps improving.** Every analysis page asks "Is *X* right?". *Yes, correct* stores the label. *Wrong stroke?* stores the corrected label and re-analyses the stored upload with that stroke, so the joint angles are compared with the right expert reference. `models/train_stroke_clip.py` adds every user-confirmed upload (`videos.confirmed_stroke`) to the training set, and `--cv` reports the updated held-out accuracy.

**v1 is still there.** The report's five models run whenever the body is tracked well enough. Their votes are shown in "Report models (v1 · pose features)" for comparison, and they are the last fallback if VideoMAE and CLIP are unavailable (`SWIMSENSEI_USE_VIDEO=0`, `SWIMSENSEI_USE_CLIP=0`).

### ⑤ Biomechanics and the expert reference (`sensing/biomechanics.py`)
This is the coaching core and it is fully interpretable.
- **Side selection**: per frame we use the body side whose 7 key landmarks (ear, shoulder, elbow, wrist, hip, knee, ankle) are most visible, exactly as the report's dataset preparation did. The far side is usually hidden underwater.
- **Angles** (x is rescaled by the video aspect ratio so angles are true angles):
  - *Elbow* (shoulder–elbow–wrist): pull-phase elbow bend; a dropped or straight arm loses propulsion.
  - *Shoulder / arm reach* (hip–shoulder–elbow): how far the arm extends forward.
  - *Hip line* (shoulder–hip–knee): piking or over-arching; a straight line means less drag.
  - *Knee* (hip–knee–ankle): kick amplitude; "bicycle" kicks bend the knee too much.
  - *Head alignment* (ear–shoulder–hip): a lifted head sinks the hips.
  - *Trunk tilt* (shoulder–hip line vs horizontal): how flat the body floats.
- **Expert reference** (`models/build_reference_profiles.py` → `models/reference_profiles.json`): the same angles computed on the **6,314 training frames** from the instructional videos, summarised per stroke as percentiles (p10, p25, median, p75, p90).
- **Comparison**: a joint sweeps through a whole range during a stroke, so we compare **distributions**, not single values. Deviation = mean |user quantile − expert quantile| over the five quantiles, in units of half the expert IQR (minimum 12°). Its sign tells the direction (too bent or too straight), and the ratio of ranges of motion (p90 − p10) tells whether a movement is too small or too big. Each angle gets a 0–100 closeness score `100·e^(−0.6·deviation)` and a status: on target < 0.35, watch < 1, fix ≥ 1.
- **Rhythm**: the wrist position relative to the shoulder is projected onto its main direction of motion (PCA). The **autocorrelation** of that signal peaks at the stroke-cycle period. The period gives the **stroke rate** (cycles per minute), and the height of the peak (0–1) gives **rhythm consistency**. We only use the longest stretch with gaps of at most 0.4 s, and need about 2 cycles; otherwise rhythm is reported as "not measurable" rather than guessed.
- **Coaching rules**: each (angle, direction) pair maps to a plain-language cue and drill tags in `COACHING_RULES`. The biggest deviations come first, mirroring the report's "priority by degree of deviation".

### ⑥ Unsupervised anomaly detection
- One **Isolation Forest** per stroke is trained on the expert frames' 6-angle vectors (5 % contamination).
- **How it works**: random trees split the data on random features and thresholds. Unusual points get isolated after very few splits, so a short average path length means an anomaly. It needs no labels of "bad technique", which we don't have.
- A user frame the forest isolates quickly is "unlike anything the experts do". These frames are orange dots on the timeline, framed in orange in the gallery, and their share feeds the score.

### ⑦ Feedback engine
- **Overall score** (0–100) = **55 %** technique (mean angle closeness) + **20 %** rhythm consistency + **15 %** stroke confidence + **10 %** anomaly-free frames. If rhythm can't be measured, its weight is dropped and the rest renormalised. If the body wasn't tracked well enough for joint angles, there is no technique score: the report shows the stroke and explains how to film for full feedback. This follows the report's "weighted combination of model confidence and biomechanical precision", with biomechanics dominant because that is what the swimmer can change.
- **Skill level**: Expert ≥ 80, Intermediate ≥ 60, otherwise Beginner.
- **Streamline & reach** = mean closeness of shoulder, hip and trunk-tilt angles.
- **Drills**: each drill in the catalogue (`backend/db/database.py`, `DRILL_CATALOGUE`) has issue tags (catch, kick, streamline …) and strokes. Each drill is scored by tag overlap with the cues, weighted by severity and rank. The top 4 become the prioritised plan, each with the issue it targets.
- **Visual feedback**: up to 8 frames are drawn with the skeleton, colour-coded by the status of each body part, with angle labels; anomalous frames are always included. Notes compare that frame's angles with the expert range.

---

## 2b. Phones and watches (`mobile/`)
The AI stays on the server; four native apps are thin clients of the same API.
- **iPhone (SwiftUI) and Android (Jetpack Compose)**: record or pick a video, watch the analysis stages, read the score, cues, annotated frames and drills, confirm or correct the stroke, browse history.
- **Apple Watch (HealthKit) and Wear OS (Health Services)**: record a pool swim with the watch's own swim algorithms (laps, strokes, distance, heart rate; Apple Watch also labels each lap's stroke style) and show the latest analysis's score, top cue and drill on the wrist.
- **Why both video and watch?** They answer different questions. The video tells you *how* you swim (body position, joint angles, stroke type); the watch tells you *how much and how hard* (distance, pace, strokes per length, heart rate) on every swim, with no camera. Strokes per length is a classic efficiency measure coaches use, so the two views reinforce each other.
- **Pairing without a password on the watch**: a TV-style device flow. The watch shows a 6-character code, you enter it in the phone app, and the watch collects a long-lived device token. You can revoke it at any time from the phone, or by unlinking on the watch itself (`backend/api/devices.py`).
- **Offline**: swims are queued on the watch and uploaded later; a client-generated id makes uploads idempotent.

### Stroke from wrist motion, and combining it with the video (`sensing/wrist_motion.py`, `backend/services/watch_motion.py`)
- **What the watch records.** Apple's and Google's swim algorithms use the motion sensors internally but share only counts. Apple Watch adds a per-lap style; Wear OS gives no style at all. So both apps also record the raw accelerometer and gyroscope, 30 times a second, and upload them with the swim.
- **The model.** A 6-second window every second → 112 features → gradient-boosted trees → rest / freestyle / breaststroke / backstroke / butterfly.
  - **Features:** per-axis statistics, the dominant stroke frequency, how regularly the wrist rotates (gyroscope autocorrelation), and the wrist's average tilt against gravity.
  - **Why this signal works:** each stroke moves the wrist differently. Freestyle and backstroke roll the arm round in opposite directions, with the body face-down versus face-up; butterfly swings both arms forward together; breaststroke makes small sweeps with a glide.
  - **Training data:** the public smartwatch dataset of Brunner et al. (ETH Zurich, ISWC 2019; 40 swimmers, 206 recordings). Every window was also mirrored and rotated to cover either wrist and crown orientation.
- **Honest accuracy**, from 5-fold cross-validation grouped by swimmer, so every number is from swimmers the model never saw:
  - 94.0% of seconds right (5 classes, the same for all four wrist/crown orientations);
  - 98.9% right *between strokes* once the second is known to be swimming;
  - 94.5% of recordings get the right main stroke.
  - The main error is breaststroke glides taken for rest (breaststroke recall is 75%); strokes are rarely confused with each other.
- **Stroke rate.** The watch arm goes round once per stroke cycle in every stroke, so the gyroscope's dominant period gives arm cycles per minute. That is directly comparable with the video's stroke rate.
  - Dataset medians: freestyle 29, breaststroke 27, backstroke 25, butterfly 35 per minute.
  - Regularity is scored against the dataset's top-decile swimmer, the stand-in for the experts the video side uses.
- **Combining with a video.** The server matches a video to the watch swim that was running when it was filmed: the app's `recorded_at`, else the file's creation time, within ±60 s.
  - **Stroke:** the camera and the wrist sense the swimmer independently, so their stroke probabilities are multiplied (naive Bayes with equal priors). The watch's vote is weighted by how much of the clip it felt as swimming.
  - **Rhythm:** the stroke rate and rhythm come from the watch, which fixes the video's frequent "rhythm not measurable".
  - **Watch synced later:** the analysis page shows the watch's view and offers a re-analysis if they disagree.
  - **Backstroke:** the video model knows only three strokes, so a watch-detected backstroke is reported, not forced into them.

## 3. Data used

| Data | Used for |
|---|---|
| `data/datasets/keypoints/all_pose_keypoints.csv`: 6,314 frames, 3 strokes, ~23 clips, 7 landmarks of the visible side | Expert reference ranges and Isolation Forests |
| `data/datasets/keypoints/pose_temporal_features.csv`: 1,513 windows × 280 features (14 landmarks) | The report's model comparison. The deployed models were trained on the 660-feature variant (all 33 landmarks), which the scaler confirms. |
| `data/datasets/youtube/`: 11 instructional videos from `urls.txt` (4 breaststroke, 3 butterfly, 4 freestyle) | Training and held-out evaluation of v2/v3 stroke classifiers |
| `supporting-files/test-videos/`: 12 clips | Held-out evaluation (`models/evaluate_on_test_videos.py`) |
| `supporting-files/drills/`: 4 demo videos | Drill library demos |
| `data/datasets/swim_imu_brunner2019/` (downloaded, git-ignored, no licence stated): Brunner et al. 2019, 40 swimmers' Android-watch accelerometer + gyroscope at 30 Hz, labelled per sample | Training and swimmer-grouped evaluation of the wrist-motion stroke model (`models/train_stroke_wrist.py`) |

---

## 4. Persistence, auth and privacy
- SQLite via SQLAlchemy: `users`, `videos`, `feedback` (the full analysis JSON is stored so any past report can be reopened), `drills`, `user_drill_progress`.
- Login returns a signed, expiring token (itsdangerous). Every user-data endpoint checks it, so users only see their own videos.
- Uploads require an explicit consent tick. `DELETE /api/videos/<id>` removes the record, the stored file and the annotated frames: the PDPA/GDPR "right to erasure" from the ethics section.

---

## 5. Honest limitations (important for the report and viva)
1. **Stroke recognition on new videos is about 87%** (v3 VideoMAE, leave-one-video-out on 31 videos, all 12 test clips right), up from 45% (v2) and 18% (v1). Every clip in the repo is classified correctly in the app, but that's in-sample. One-arm drills and talk-heavy tutorials are the remaining failure cases. Confirm or correct the stroke in the app; each correction is training data. The figures below describe the original v1 models.
   **Window-level vs video-level accuracy.** The 98 % / 97.7 % figures come from a *random* split of windows. Overlapping windows from the same video land in both train and test, so the test set mostly contains videos the model has already seen. On whole, held-out videos the deployed ensemble is far less accurate; run `models/evaluate_on_test_videos.py` (our run: 2/11 videos correct). A quick experiment with pose-normalised features (coordinates relative to the hip, scaled by torso length, mirrored to one facing direction) and **video-grouped** cross-validation gave only ~45–50 % window accuracy. The bottleneck is **data diversity** (≈20 instructional videos), not the algorithm. **Recommended next steps:** split by video (`GroupKFold`), normalise poses for position and scale, collect more swimmers and camera angles, and add backstroke.
2. The GB explanation shows a lot of weight on **face and foot landmarks**, a sign that the 660-feature models partly memorise camera framing rather than technique. Pose normalisation would help.
3. Expert ranges come from instructional clips (some slow-motion, edited), so stroke-rate references are approximate.
4. Monocular 2-D angles: depth is estimated and the far side is hidden. **Speed** can't be measured without a known distance in the frame, so the app reports stroke rate instead of the old hard-coded "1.2 m/s".
5. Feedback supplements, never replaces, a qualified coach.
6. **Wrist motion** (94% per second, 98.9% between strokes, on unseen swimmers) comes from one dataset recorded on one Android watch model. Apple Watch data is converted to the same units and axes, but no Apple Watch swims were part of training or testing. Matching a video to a swim relies on clocks and file metadata being right to within a minute.

Held-out evaluation result (`models/evaluate_on_test_videos.py`, 11 clips with a detectable swimmer): see the table printed by the script. At the time of writing the ensemble got **2 of 11 videos right (18%)**. Per model: SVM 4/11, CNN 2/11, RF 2/11, TCN 2/11, GB 1/11. Most clips were called breaststroke, so the models have learnt the training videos rather than general stroke patterns.

---

## 6. What changed from the original MVP
| Before | Now |
|---|---|
| Backend loaded models from an empty `models/pretrained-models/` folder, so it crashed on start | Model folder auto-detected (`config.py`) |
| CNN received **unscaled** features (training used scaled) | All five models get identically scaled input |
| Only GB, SVM and CNN used, as a hard majority vote on one averaged vector | All 5 models, weighted soft vote per window, averaged over the clip (v1) |
| Stroke right on 2/11 test clips | v3 VideoMAE motion classifier: 87% (27/31) on never-seen videos, all 12 test clips right held out; user corrections retrain it |
| A clip with too few detected poses was rejected | Stroke-only report from the video classifier, with filming advice |
| 5 fps sampling (training used 10 fps) | 10 fps, matching training |
| Score = detection rate; speed hard-coded 1.2; efficiency/consistency formulas of the detection rate | Real biomechanics vs expert reference, rhythm via autocorrelation, unsupervised anomaly rate |
| Generic suggestions picked by score bucket | Prioritised, angle-specific coaching cues |
| First 10 raw frames as "visual feedback" | Skeleton overlays colour-coded by status, with angle labels and notes |
| No auth on data endpoints; every upload saved as user 1 | Token auth, per-user history, delete-my-data |
| Drills: 4 freestyle drills, unrelated to feedback | 13-drill catalogue tagged by issue and stroke, recommended from cues, completion persisted |
| Synchronous upload with a spinner | Background job with live pipeline stages |
| Mock sensing module, dead services, fake seed data | Removed |
