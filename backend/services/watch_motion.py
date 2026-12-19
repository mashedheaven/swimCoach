"""
Watch motion on the server.

1. A watch uploads a pool swim together with the wrist's accelerometer and
   gyroscope (sensing/wrist_motion.py describes the format). process_motion()
   stores the recording and classifies it: style every second, a timeline of
   segments, time per style, stroke rate.
2. When a video is uploaded, video_time() reads when it was filmed (sent by the
   app, else the file's own metadata) and find_session() looks for a watch swim
   that was running at that moment.
3. evidence() says what the watch felt during the video's seconds; the analysis
   (services/swimcoach.py) combines that with the video classifier and uses the
   watch's stroke rate and rhythm.
4. If the watch syncs after the video was analysed, link_videos() connects them
   and the analysis page shows the watch's view (endpoints.get_analysis).
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional

from config import MOTION_DIR, STROKE_WRIST_MODEL
from sensing import wrist_motion as wm

MATCH_SLACK_S = 60          # clocks and "when did recording start" metadata are a little loose
DEFAULT_CONSISTENCY_REF = 0.83

_model: Optional[wm.WristStrokeModel] = None
_model_error: Optional[str] = None
_lock = threading.Lock()


def get_model() -> Optional[wm.WristStrokeModel]:
    global _model, _model_error
    with _lock:
        if _model is None and _model_error is None:
            try:
                _model = wm.WristStrokeModel(STROKE_WRIST_MODEL)
            except Exception as e:  # the app keeps working without it, swims just aren't classified
                _model_error = str(e)
                print(f"⚠️  Wrist-motion stroke model unavailable: {e}")
        return _model


def model_info() -> Dict:
    m = get_model()
    return m.meta if m else {"available": False, "error": _model_error}


def _consistency_ref() -> float:
    """What counts as a fully regular rhythm (score 100): the 90th percentile of the 40 dataset swimmers.
    The video side scores against expert clips; the dataset has no skill labels, so its top decile stands in."""
    m = get_model()
    ref = ((m.meta if m else {}).get("rhythm_reference") or {}).get("consistency_p90")
    return float(ref) if ref else DEFAULT_CONSISTENCY_REF


def iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


def to_utc_naive(value) -> Optional[datetime]:
    """ISO-8601 (any offset, 'Z', or '+0800' without the colon) → naive UTC datetime."""
    if not value:
        return None
    s = str(value).strip().replace("Z", "+00:00")
    s = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", s)
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _epoch(dt: datetime) -> float:
    return dt.replace(tzinfo=timezone.utc).timestamp()


# ---------------------------------------------------------------- swims
def process_motion(session, payload: Dict) -> Dict:
    """Decode, store and classify a swim's wrist motion. The session must already have an id."""
    model = get_model()
    if model is None:
        raise RuntimeError("the wrist-motion model isn't installed (run models/train_stroke_wrist.py)")
    t0, t, acc, gyro, meta = wm.decode_payload(payload)
    if len(t) < 2:
        raise ValueError("motion has fewer than 2 samples")
    grid, acc30, gyro30 = wm.resample(t, acc, gyro)
    summary, times, probs = wm.analyse(acc30, gyro30, model)
    first = t0 + float(grid[0])
    span = float(t[-1] - t[0])
    summary.update(started_at=iso(datetime.utcfromtimestamp(first)), duration_s=round(span, 1), samples=int(len(t)),
                   sample_rate_hz=round((len(t) - 1) / span, 1) if span > 0 else None, **meta)
    rel = Path(str(session.user_id)) / f"{session.id}.npz"
    wm.save_npz(MOTION_DIR / rel, first, acc30, gyro30, times, probs, meta)
    session.motion_file = str(rel)
    session.motion_json = json.dumps(summary)
    session.motion_style = summary.get("style")
    return summary


def delete_motion(session) -> None:
    if session.motion_file:
        (MOTION_DIR / session.motion_file).unlink(missing_ok=True)


def session_span(session):
    s0 = session.started_at
    return s0, s0 + timedelta(seconds=session.duration_s or 0)


def link_videos(db, session) -> List[int]:
    """The watch synced after the video was analysed: remember which of the swimmer's videos it covers."""
    from db.database import Video
    if not session.motion_file or not session.started_at:
        return []
    s0, s1 = session_span(session)
    s0, s1 = s0 - timedelta(seconds=MATCH_SLACK_S), s1 + timedelta(seconds=MATCH_SLACK_S)
    linked = []
    for v in db.query(Video).filter(Video.user_id == session.user_id, Video.swim_session_id.is_(None),
                                    Video.recorded_at.isnot(None), Video.recorded_at <= s1).all():
        if v.recorded_at + timedelta(seconds=v.duration_s or 0) >= s0:
            v.swim_session_id = session.id
            linked.append(v.id)
    return linked


# ---------------------------------------------------------------- videos
def _ffprobe() -> Optional[str]:
    return shutil.which("ffprobe") or next((p for p in ("/opt/homebrew/bin/ffprobe", "/usr/local/bin/ffprobe",
                                                        "/usr/bin/ffprobe") if Path(p).exists()), None)


def probe_video(path) -> Dict:
    """Duration and the recording's creation time from the file's metadata (ffprobe)."""
    out = {"recorded_at": None, "duration_s": None}
    exe = _ffprobe()
    if exe:
        try:
            r = subprocess.run([exe, "-v", "error", "-show_entries", "format=duration:format_tags", "-of", "json", str(path)],
                               capture_output=True, text=True, timeout=20)
            fmt = json.loads(r.stdout or "{}").get("format", {})
            if fmt.get("duration"):
                out["duration_s"] = round(float(fmt["duration"]), 2)
            tags = {k.lower(): v for k, v in (fmt.get("tags") or {}).items()}
            # iPhone files carry the local start time with its offset; creation_time is UTC
            for key in ("com.apple.quicktime.creationdate", "creation_time"):
                dt = to_utc_naive(tags.get(key))
                if dt and dt.year > 2000:
                    out["recorded_at"] = dt
                    break
        except Exception as e:
            print(f"⚠️  ffprobe failed on {path}: {e}")
    if out["duration_s"] is None:
        try:
            import cv2
            cap = cv2.VideoCapture(str(path))
            fps, n = cap.get(cv2.CAP_PROP_FPS) or 0, cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
            cap.release()
            if fps > 0 and n > 0:
                out["duration_s"] = round(n / fps, 2)
        except Exception:
            pass
    return out


def video_time(path, recorded_at_from_app: Optional[str] = None) -> Dict:
    """When the video was filmed: the app's value if it sent one (it knows when it started recording),
    else the file's metadata."""
    info = probe_video(path)
    app_time = to_utc_naive(recorded_at_from_app)
    if app_time:
        info.update(recorded_at=app_time, source="app")
    elif info["recorded_at"]:
        info["source"] = "file_metadata"
    else:
        info["source"] = None
    return info


def find_session(db, user_id: int, recorded_at: Optional[datetime], duration_s: Optional[float]):
    """The swimmer's watch swim (with motion) that was running while the video was filmed."""
    from db.database import SwimSession
    if recorded_at is None:
        return None
    v0 = recorded_at - timedelta(seconds=MATCH_SLACK_S)
    v1 = recorded_at + timedelta(seconds=(duration_s or 0) + MATCH_SLACK_S)
    best, best_overlap = None, 0.0
    for s in db.query(SwimSession).filter(SwimSession.user_id == user_id, SwimSession.motion_file.isnot(None),
                                          SwimSession.started_at <= v1) \
                                  .order_by(SwimSession.started_at.desc()).limit(20).all():
        s0, s1 = session_span(s)
        overlap = (min(s1, v1) - max(s0, v0)).total_seconds()
        if overlap > best_overlap:
            best, best_overlap = s, overlap
    return best


def evidence(session, recorded_at: Optional[datetime], duration_s: Optional[float]) -> Optional[Dict]:
    """What the watch felt while the video was filmed (or over the whole swim if the times don't line up)."""
    if not session or not session.motion_file:
        return None
    path = MOTION_DIR / session.motion_file
    if not path.exists():
        return None
    data = wm.load_npz(path)
    t0, times, probs, gyro = float(data["t0"]), data["times"], data["probs"], data["gyro"]
    length = len(gyro) / wm.RATE
    aligned = False
    if recorded_at is not None:
        a = _epoch(recorded_at) - t0
        b = a + max(duration_s or 0.0, 3.0)
        aligned = b > 0 and a < length
    if not aligned:
        a, b = 0.0, length
    ev = wm.evidence_for_span(times, probs, gyro, max(0.0, a), min(b, length))
    if ev is None:
        return None
    if not aligned:   # a manual link to a swim filmed at an unknown moment: weaker evidence
        ev["swimming_fraction"] = round(ev["swimming_fraction"] * 0.5, 3)
    ev.update(swim_session_id=session.id, source=session.source, aligned=aligned,
              span_s=[round(max(0.0, a), 1), round(min(b, length), 1)], swim_started_at=iso(session.started_at),
              consistency_reference=_consistency_ref())
    return ev


def evidence_for_video(db, user_id: int, recorded_at: Optional[datetime], duration_s: Optional[float],
                       swim_session_id: Optional[int] = None) -> Optional[Dict]:
    from db.database import SwimSession
    session = None
    if swim_session_id:
        session = db.query(SwimSession).filter(SwimSession.id == swim_session_id, SwimSession.user_id == user_id).first()
    if session is None:
        session = find_session(db, user_id, recorded_at, duration_s)
    return evidence(session, recorded_at, duration_s) if session else None
