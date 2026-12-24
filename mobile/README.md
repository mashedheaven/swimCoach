# SwimSensei on phones and watches

Four native apps share the existing Flask backend (`backend/`). All the AI (VideoMAE stroke recognition, MediaPipe pose, biomechanics, anomaly detection) stays on the server, so the apps are thin, fast and identical in what they report.

| App | Folder | Stack | What it does |
|---|---|---|---|
| iPhone | `ios/SwimSensei` | SwiftUI, iOS 17+ | Log in, record or pick a swim video, live analysis progress, score and coaching cues, annotated frames, drills, stroke confirm/correct, history, link a watch, watch swims |
| Apple Watch | `ios/SwimSenseiWatch` | SwiftUI + HealthKit + CoreMotion, watchOS 10+ | Pair by code, latest score / top cue / drill on the wrist, pool-swim workout (laps, strokes, distance, heart rate, per-lap stroke style), records the wrist's motion for SwimSensei's stroke model, water lock, offline queue, uploads swims |
| Android phone | `android/app` | Kotlin + Jetpack Compose, Android 11+ | Same features as the iPhone app |
| Wear OS | `android/wear` | Kotlin + Compose for Wear OS + Health Services + SensorManager, Wear OS 3+ | Same features as the Apple Watch app, standalone (works without a phone). The wrist-motion recording is how a Wear OS watch gets a stroke style at all |

`ios/Shared` and `android/shared` hold the API client and models used by both the phone and the watch on each platform.

## How the pieces connect

```
 iPhone / Android app ──┐                         ┌── Apple Watch / Wear OS app
   video upload,        │   HTTPS/HTTP + token    │     pairing code, pool swims,
   results, history     ▼                         ▼     today's focus
                  Flask API (backend/api/endpoints.py, backend/api/devices.py)
                         │
            AI pipeline (VideoMAE · CLIP · MediaPipe · biomechanics · Isolation Forest)
                         │
                  SQLite: users, videos, feedback, swim_sessions, device_links
```

### Pairing a watch (no password on a tiny screen)
A TV-style device flow:
1. The watch calls `POST /api/device/code` and shows a 6-character code (valid 10 minutes).
2. You type it into the phone app (Watch tab) or anything signed in, which calls `POST /api/device/link`.
3. The watch polls `POST /api/device/token` with a secret only it knows, receives a long-lived **device token** (1 year, separate signing salt) and is signed in. The code is single-use.
4. Unlink a watch from the phone app, or from the watch itself (it calls `DELETE /api/device` with its own token). Either way its token stops working immediately.

### What the watches measure
Both watches use the platform's own swim algorithms. Pool length is set before the swim.

| Metric | Apple Watch (HealthKit `HKWorkoutSession`, `.swimming` + `.pool`) | Wear OS (Health Services `ExerciseType.SWIMMING_POOL`) |
|---|---|---|
| Laps, distance | ✓ (lap events, `distanceSwimming`) | ✓ (`SWIMMING_LAP_COUNT`, `DISTANCE_TOTAL`) |
| Stroke count | ✓ (`swimmingStrokeCount`) | ✓ (`SWIMMING_STROKES`) |
| Heart rate | ✓ | ✓ |
| Stroke style per lap | ✓ (freestyle / backstroke / breaststroke / butterfly from `HKMetadataKeySwimmingStrokeStyle`) | – (not exposed by Health Services) |
| Calories | ✓ | ✓ |
| Stroke style every second, from wrist motion (SwimSensei's model, on the server) | ✓ | ✓ |
| Stroke rate and rhythm, from wrist motion | ✓ | ✓ |

Each swim is uploaded to `POST /api/swim_sessions` with a client-generated id, so retries never duplicate it. If the watch is offline the swim is queued and sent later; a swim the server rejects is dropped instead of retried forever. The phone app's Watch tab and the watch's home screen show pace per 100 m, strokes per lap and weekly totals. The video analysis tells you *how* you swim; the watch tells you *how much* and *how hard*.

### Wrist motion: a stroke timeline, and the link to videos
**On the watch.** During a swim both apps also record the wrist's accelerometer and gyroscope, 30 times a second (`SwimSenseiWatch/MotionRecorder.swift`, `wear/.../MotionRecorder.kt`). This needs no permission prompt. The Apple Watch converts CoreMotion's g units to the Android convention the model was trained on. Samples are packed as 16-bit integers and compressed with raw DEFLATE, about 1.8 MB per hour, and sent with the swim as `motion` (format in `sensing/wrist_motion.decode_payload`). Offline, the recording waits in a file next to the upload queue.

**On the server** (`sensing/wrist_motion.py`, `backend/services/watch_motion.py`):
- Every second, a 6-second window of motion is classified as rest, freestyle, breaststroke, backstroke or butterfly. The model is gradient-boosted trees on 112 features: per-axis statistics, how fast and how regularly the wrist rotates, the dominant frequency, and the wrist's tilt against gravity.
- The labels are smoothed into a timeline of segments. Each swimming segment gets a stroke rate (arm cycles per minute, from the gyroscope's autocorrelation).
- The swim's `motion` field carries the timeline, the time per stroke and the main stroke. The phone apps draw it as a coloured bar, and the watch summary shows the stroke and stroke rate.

**Accuracy.** The model was trained on the public smartwatch swimming dataset of Brunner et al. (ETH Zurich, ISWC 2019; 40 swimmers, 206 recordings). On swimmers it never saw (5-fold cross-validation grouped by swimmer):
- 94.0% of seconds are classified correctly.
- Once a second is known to be swimming, 98.9% are the right stroke.
- 94.5% of recordings get the right main stroke.

Training windows are mirrored and rotated, so it works on either wrist and either crown orientation; all four orientations score the same. The weak spot is breaststroke glides, which are sometimes taken for rest (breaststroke recall is 75%). Details are in `models/stroke_wrist_v1.json` (`python -I models/train_stroke_wrist.py`).

**Together with a video.**
- When a video is uploaded, the server works out when it was filmed: the app sends `recorded_at` for in-app recordings, otherwise it reads the file's creation time with ffprobe.
- It then looks for the swimmer's watch swim that was running at that moment (±60 s). If it finds one, the analysis:
  - multiplies the watch's stroke probabilities for those seconds with the video classifier's (the camera and the wrist sense the swimmer independently), weighted by how much of the clip the watch felt as swimming;
  - takes the stroke rate and rhythm from the watch, which feels every arm cycle while the camera often loses the wrist.
- If the watch syncs after the video was analysed, the analysis page still shows the watch's view, and offers to re-analyse if the watch disagrees.
- The video model only knows three strokes, so a watch-detected backstroke is reported rather than forced into one of them.

Swims can be deleted from the phone apps' Watch tab (swipe on iPhone, "Delete swim" on Android), which also deletes the motion recording.

To see all of this without a real watch:
```bash
backend/venv/bin/python -I models/demo_watch_replay.py setup
backend/venv/bin/python -I models/demo_watch_replay.py cleanup
```
The first command replays dataset recordings through the API exactly as a watch would upload them, then uploads videos filmed "during" those swims. The second deletes everything it created.

## Running

Start the backend first (`./run_local.sh` from the repo root). It listens on `0.0.0.0:5001`.

| Where the app runs | Server address to use |
|---|---|
| iOS Simulator / Apple Watch simulator | `http://localhost:5001` (default) |
| Android emulator / Wear OS emulator | `http://10.0.2.2:5001` (default) |
| Real phone or watch | `http://<your Mac's Wi-Fi IP>:5001`, set on the login screen (phone) or the Server button on the pairing screen (watch) |

### iOS + Apple Watch
```bash
cd mobile/ios
xcodegen generate          # project.yml → SwimSensei.xcodeproj (already generated in the repo)
open SwimSensei.xcodeproj  # pick the SwimSensei scheme; set your Team under Signing to run on a device
```
Command-line build for the simulators. Xcode signs it to run locally, which embeds the HealthKit entitlement the watch app needs. Don't add `CODE_SIGNING_ALLOWED=NO`, or HealthKit refuses to start a workout:
```bash
xcodebuild -project SwimSensei.xcodeproj -scheme SwimSensei -destination 'generic/platform=iOS Simulator' -derivedDataPath build build
```
The watch app is embedded in the iPhone app. To run it in the Apple Watch simulator, first get the watchOS simulator runtime once with `xcodebuild -downloadPlatform watchOS`, then:
```bash
xcrun simctl install <watch-udid> build/Build/Products/Debug-watchsimulator/SwimSenseiWatch.app
xcrun simctl launch <watch-udid> com.swimsensei.app.watchkitapp
```
During a workout the watchOS simulator generates fake data (distance, strokes, heart rate, energy and lap events), so you can test a pool swim from start to upload. It labels every lap's stroke style "mixed". After a swim, the simulator's Health often stops answering, and the app says so: restart the simulator before the next one. Real swim detection, per-lap stroke styles and water lock need a real Apple Watch and a signing team.

### Android + Wear OS
Requires JDK 17 and the Android SDK (`ANDROID_HOME`).
```bash
cd mobile/android
./gradlew :app:assembleDebug :wear:assembleDebug
adb -s <phone> install app/build/outputs/apk/debug/app-debug.apk
adb -s <watch> install wear/build/outputs/apk/debug/wear-debug.apk
```
On the Wear OS emulator you can feed fake swim data to Health Services:
```bash
adb -s <watch> shell am broadcast -a whs.USE_SYNTHETIC_PROVIDERS com.google.android.wearable.healthservices
adb -s <watch> shell am broadcast -a whs.synthetic.user.START_SWIMMING com.google.android.wearable.healthservices
adb -s <watch> shell am broadcast -a whs.synthetic.user.STOP_EXERCISE com.google.android.wearable.healthservices
```

## Verified so far
- iPhone app in the iOS 27 simulator: login, dashboard, analysis detail with annotated frames, linking a watch by code, watch swims list.
- Apple Watch app in the watchOS 27 simulator (Series 12, paired with the iPhone simulator). These steps worked:
  - It showed a code, and entering that code in the iPhone app paired it.
  - The home screen showed the latest analysis, top cue, drill and this week's totals.
  - The HealthKit permission screens.
  - A 25 m pool swim with simulated data: time, distance, laps, strokes, heart rate, pause and resume.
  - The swim summary and upload; both test swims then appeared in the iPhone app's Watch tab.
  - Unlinking from the watch revoked its link on the server.
- Android app on an Android 16 emulator: login, dashboard, analysis detail, and the Watch tab (linking, linked devices, watch swims with rounded heart rate).
- Wear OS app on a Wear OS 6 emulator:
  - It paired with the Android app by code.
  - The home screen showed the latest analysis and this week's totals ("1 swim · 45 m · 0:19").
  - A 25 m pool swim with synthetic Health Services data (time, distance, heart rate), then the summary ("1 lap · 0 strokes") and upload. The synthetic provider doesn't emit lap or stroke counts, so laps fell back to completed lengths (distance ÷ pool length).
  - Unlinking from the watch revoked its link on the server, and the phone stopped listing it.
- Wrist motion and the video link:
  - **Server, with dataset recordings replayed through the API** (`models/demo_watch_replay.py`). One swimmer's freestyle, breaststroke and backstroke recordings were joined into a 10-minute swim, and it came back as those three strokes in order, with the wall turns as short rests.
  - A freestyle video filmed during that swim was combined with the watch: the video alone said freestyle 71%, combined it's 100%. Its stroke rate and rhythm came from the watch.
  - A butterfly video analysed before its swim synced showed the watch's view once the swim arrived.
  - **Wear OS emulator:** the motion recorder's upload decoded on the server (1,203 samples over 38 s, 31.5 Hz; gravity 9.81 m/s², gyroscope 0, so "rest").
  - **Android phone and web app:** swim timelines and the watch card on the analysis page.
  - **Not run:**
    - Apple Watch motion recording: the watchOS simulator has no motion sensors. It compiles, and without motion the swim uploads as before.
    - The iPhone app's new timeline and watch card: they compile, but the iOS simulator stalled after a reboot.

## Before shipping to a store
- Serve the backend over **HTTPS**; the apps allow plain HTTP only for local development (`NSAllowsArbitraryLoads`, `cleartextTrafficPermitted`).
- iOS: set the signing team, add app icons, and fill in HealthKit privacy details for App Review.
- Android: add a release signing config, app icons and adaptive icons; the phone and Wear apps share `applicationId com.swimsensei.app` so Play links them.
- The apps keep the session token in the Keychain. If the Keychain isn't available (for example a simulator build made with `CODE_SIGNING_ALLOWED=NO`), they fall back to `UserDefaults`.
