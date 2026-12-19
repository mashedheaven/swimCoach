"""SwimSensei REST API.

Auth      POST /api/signup, /api/login, /api/forgot-password, /api/reset-password, GET /api/me
Analysis  POST /api/analyze (async job)  → GET /api/jobs/<id>  (stage, progress, result)
          POST /api/upload  (synchronous, kept for the Postman collection)
History   GET /api/videos, GET /api/analysis/<video_id>, DELETE /api/videos/<video_id>
          GET /api/get_videos (legacy alias)
Drills    GET /api/get_drills[?video_id=], POST /api/complete_drill
System    GET /api/health, GET /api/models
Media     GET /api/media/<path> (annotated frames), GET /api/videos/drills/<file>
Devices   pairing, watch swim sessions and watch summary live in api/devices.py
"""

import json
import os
import threading
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from functools import wraps
from pathlib import Path

from flask import Blueprint, abort, current_app, g, jsonify, request, send_from_directory
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from config import DRILL_VIDEO_DIRS, STATIC_DIR, UPLOAD_DIR
from db.database import Drill, Feedback, User, UserDrillProgress, Video, get_db, loads

api_bp = Blueprint("api", __name__, url_prefix="/api")

ALLOWED_EXT = {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm"}
TOKEN_MAX_AGE = 60 * 60 * 24 * 14  # 14 days
DEVICE_TOKEN_MAX_AGE = 60 * 60 * 24 * 365  # watches/phones linked by pairing code stay signed in for a year

# One analysis at a time: MediaPipe/TensorFlow objects are shared and not thread-safe.
_executor = ThreadPoolExecutor(max_workers=1)
_jobs = {}
_jobs_lock = threading.Lock()


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------
def _serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="swimsensei-auth")


def make_token(user_id: int) -> str:
    return _serializer().dumps({"uid": user_id})


def _device_serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="swimsensei-device")


def make_device_token(user_id: int, device_id: str) -> str:
    return _device_serializer().dumps({"uid": user_id, "dev": device_id})


def _decode_token(token: str):
    """Session token (web/phone login) or device token (paired watch). Returns (payload, error)."""
    try:
        return _serializer().loads(token, max_age=TOKEN_MAX_AGE), None
    except SignatureExpired:
        return None, "Session expired, please log in again"
    except BadSignature:
        pass
    try:
        data = _device_serializer().loads(token, max_age=DEVICE_TOKEN_MAX_AGE)
    except SignatureExpired:
        return None, "Device link expired, pair this device again"
    except BadSignature:
        return None, "Invalid session"
    from db.database import DeviceLink
    with get_db() as db:
        link = db.query(DeviceLink).filter(DeviceLink.device_id == data.get("dev")).first()
        if not link or link.revoked or link.user_id != data.get("uid"):
            return None, "This device was unlinked, pair it again"
        link.last_seen = datetime.utcnow()
        db.commit()
    return data, None


def auth_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        token = header[7:] if header.startswith("Bearer ") else request.args.get("token")
        if not token:
            return jsonify({"error": "Authentication required"}), 401
        data, err = _decode_token(token)
        if err:
            return jsonify({"error": err}), 401
        g.device_id = data.get("dev")
        with get_db() as db:
            user = db.get(User, data.get("uid"))
            if not user:
                return jsonify({"error": "User not found"}), 401
            g.user_id, g.user_name, g.user_email = user.id, user.name, user.email
        return fn(*args, **kwargs)
    return wrapper


def user_payload(user):
    return {"id": user.id, "name": user.name, "email": user.email}


# ---------------------------------------------------------------------------
# Account endpoints
# ---------------------------------------------------------------------------
@api_bp.route("/signup", methods=["POST"])
def signup():
    data = request.get_json(silent=True) or {}
    name, email, password = (data.get("name") or "").strip(), (data.get("email") or "").strip().lower(), data.get("password") or ""
    if not name or not email or not password:
        return jsonify({"error": "Name, email, and password are required"}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400
    with get_db() as db:
        if db.query(User).filter(User.email == email).first():
            return jsonify({"error": "An account with this email already exists"}), 400
        user = User(name=name, email=email, password_hash=generate_password_hash(password))
        db.add(user)
        db.commit()
        db.refresh(user)
        return jsonify({"message": "Account created", "token": make_token(user.id), "user": user_payload(user)}), 201


@api_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email, password = (data.get("email") or "").strip().lower(), data.get("password") or ""
    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400
    with get_db() as db:
        user = db.query(User).filter(User.email == email).first()
        if not user or not check_password_hash(user.password_hash, password):
            return jsonify({"error": "Invalid email or password"}), 401
        return jsonify({"message": "Login successful", "token": make_token(user.id), "user": user_payload(user),
                        "name": user.name, "email": user.email}), 200


@api_bp.route("/me", methods=["GET"])
@auth_required
def me():
    return jsonify({"user": {"id": g.user_id, "name": g.user_name, "email": g.user_email}})


@api_bp.route("/forgot-password", methods=["POST"])
def forgot_password():
    """Prototype flow: confirms the account exists so the UI can show the reset form.

    A production system would e-mail a single-use, time-limited reset token instead.
    """
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    if not email:
        return jsonify({"error": "Email is required"}), 400
    with get_db() as db:
        if not db.query(User).filter(User.email == email).first():
            return jsonify({"error": "Email not found"}), 404
    return jsonify({"message": "Account found. Choose a new password."}), 200


@api_bp.route("/reset-password", methods=["POST"])
def reset_password():
    data = request.get_json(silent=True) or {}
    email, new_password = (data.get("email") or "").strip().lower(), data.get("password") or ""
    if not email or not new_password:
        return jsonify({"error": "Email and new password required"}), 400
    if len(new_password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400
    with get_db() as db:
        user = db.query(User).filter_by(email=email).first()
        if not user:
            return jsonify({"error": "User not found"}), 404
        user.password_hash = generate_password_hash(new_password)
        db.commit()
    return jsonify({"message": "Password reset successful. Please log in."}), 200


# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------
def _save_upload():
    file = request.files.get("file")
    if not file or not file.filename:
        abort(400, description="No video file provided")
    original = secure_filename(file.filename) or "video.mp4"
    ext = Path(original).suffix.lower()
    if ext not in ALLOWED_EXT:
        abort(400, description=f"Unsupported file type {ext}. Please upload MP4 or MOV.")
    stored = f"{uuid.uuid4().hex[:10]}_{original}"
    path = UPLOAD_DIR / stored
    file.save(path)
    return original, stored, path


def _drill_dicts(db):
    return [drill_to_dict(d) for d in db.query(Drill).order_by(Drill.priority).all()]


def _persist(user_id, original, stored, result, video_id=None, video_time=None, swim_session_id=None):
    with get_db() as db:
        if video_id:  # re-analysis of an existing upload: replace its feedback
            video = db.query(Video).filter(Video.id == video_id, Video.user_id == user_id).first()
            video.stroke_type = result["stroke"]
            if swim_session_id:
                video.swim_session_id = swim_session_id
            for fb in list(video.feedbacks):
                db.delete(fb)
            db.commit()
        else:
            vt = video_time or {}
            video = Video(user_id=user_id, filename=original, stored_filename=stored,
                          stroke_type=result["stroke"], upload_time=datetime.utcnow(),
                          recorded_at=vt.get("recorded_at"), duration_s=vt.get("duration_s"),
                          recorded_at_source=vt.get("source"), swim_session_id=swim_session_id)
            db.add(video)
            db.commit()
            db.refresh(video)
        s, m = result["scores"], result["metrics"]
        db.add(Feedback(
            video_id=video.id, stroke_detected=result["stroke"],
            suggestions=json.dumps(result["feedback"]["suggestions"]),
            score=s["overall"], technique=s["technique"], stroke_efficiency=s["efficiency"],
            consistency=s["consistency"], stroke_rate=m.get("strokeRate"),
            confidence=result["classification"]["confidence"], skill_level=result["skillLevel"],
            results_json=json.dumps(result), timestamp=datetime.utcnow(),
        ))
        db.commit()
        return video.id


def _watch_for(user_id, video_time=None, video_id=None):
    """What a watch felt while this video was filmed, if a watch swim with motion covers it.
    Never fails the analysis: without watch data the video is analysed on its own."""
    from services import watch_motion
    try:
        with get_db() as db:
            if video_id:   # re-analysis: use what we stored for the upload
                v = db.query(Video).filter(Video.id == video_id, Video.user_id == user_id).first()
                if not v:
                    return None
                return watch_motion.evidence_for_video(db, user_id, v.recorded_at, v.duration_s, v.swim_session_id)
            vt = video_time or {}
            return watch_motion.evidence_for_video(db, user_id, vt.get("recorded_at"), vt.get("duration_s"))
    except Exception:
        traceback.print_exc()
        return None


def _video_time(path):
    from services import watch_motion
    try:
        return watch_motion.video_time(path, request.form.get("recorded_at"))
    except Exception:
        traceback.print_exc()
        return {}


def _run_analysis(job_id, user_id, original, stored, path, stroke_hint, drills, video_id=None, video_time=None):
    from services.swimcoach import AnalysisError, get_coach

    def progress(stage, pct):
        with _jobs_lock:
            _jobs[job_id].update(stage=stage, stage_progress=round(float(pct), 3))

    try:
        progress("Loading AI models", 0)
        coach = get_coach()
        progress("Looking for watch data", 0)
        watch = _watch_for(user_id, video_time, video_id)
        result = coach.analyze(str(path), stroke_hint=stroke_hint, drills=drills, progress=progress, watch=watch)
        result["filename"] = original
        result["video_id"] = _persist(user_id, original, stored, result, video_id=video_id, video_time=video_time,
                                      swim_session_id=(watch or {}).get("swim_session_id"))
        with _jobs_lock:
            _jobs[job_id].update(status="done", stage="Done", result=result)
    except AnalysisError as e:
        with _jobs_lock:
            _jobs[job_id].update(status="error", error=str(e), tips=e.tips, details=e.details)
    except Exception as e:  # unexpected
        traceback.print_exc()
        with _jobs_lock:
            _jobs[job_id].update(status="error", error=f"Analysis failed: {e}", tips=[])


@api_bp.route("/analyze", methods=["POST"])
@auth_required
def analyze():
    original, stored, path = _save_upload()
    stroke_hint = request.form.get("stroke") or None
    video_time = _video_time(path)   # optional form field "recorded_at" (ISO-8601) when the app knows it
    with get_db() as db:
        drills = _drill_dicts(db)
    job_id = uuid.uuid4().hex
    with _jobs_lock:
        _jobs[job_id] = {"status": "running", "stage": "Queued", "stage_progress": 0, "user_id": g.user_id,
                         "filename": original, "created": datetime.utcnow().isoformat()}
    _executor.submit(_run_analysis, job_id, g.user_id, original, stored, path, stroke_hint, drills, None, video_time)
    return jsonify({"job_id": job_id}), 202


@api_bp.route("/jobs/<job_id>", methods=["GET"])
@auth_required
def job_status(job_id):
    with _jobs_lock:
        job = dict(_jobs.get(job_id) or {})
    if not job or job.get("user_id") != g.user_id:
        return jsonify({"error": "Job not found"}), 404
    job.pop("user_id", None)
    return jsonify(job)


@api_bp.route("/upload", methods=["POST"])
@auth_required
def upload_video():
    """Synchronous variant of /analyze (blocks until the analysis is finished)."""
    from services.swimcoach import AnalysisError, get_coach
    original, stored, path = _save_upload()
    video_time = _video_time(path)
    watch = _watch_for(g.user_id, video_time)
    with get_db() as db:
        drills = _drill_dicts(db)
    try:
        result = get_coach().analyze(str(path), stroke_hint=request.form.get("stroke"), drills=drills, watch=watch)
    except AnalysisError as e:
        return jsonify({"status": "error", "error": str(e), "tips": e.tips}), 422
    result["filename"] = original
    result["video_id"] = _persist(g.user_id, original, stored, result, video_time=video_time,
                                  swim_session_id=(watch or {}).get("swim_session_id"))
    return jsonify({"status": "success", "filename": original, "results": result})


# ---------------------------------------------------------------------------
# History
# ---------------------------------------------------------------------------
def _history_row(video):
    fb = sorted(video.feedbacks, key=lambda f: f.timestamp or datetime.min, reverse=True)[0] if video.feedbacks else None
    res = loads(fb.results_json, {}) if fb else {}
    return {
        "video_id": video.id,
        "filename": video.filename,
        "stroke": video.stroke_type,
        "upload_time": (video.upload_time.isoformat() + "Z") if video.upload_time else None,
        "score": fb.score if fb else None,
        "skill_level": fb.skill_level if fb else None,
        "confidence": fb.confidence if fb else None,
        "suggestions": loads(fb.suggestions, []) if fb else [],
        "metrics": {
            "technique": fb.technique if fb else None,
            "strokeEfficiency": fb.stroke_efficiency if fb else None,
            "consistency": fb.consistency if fb else None,
            "strokeRate": fb.stroke_rate if fb else None,
        },
        "thumbnail": (res.get("frames") or [{}])[0].get("url") if res else None,
        "confirmed_stroke": video.confirmed_stroke,
    }


@api_bp.route("/videos", methods=["GET"])
@api_bp.route("/get_videos", methods=["GET"])
@auth_required
def get_videos():
    with get_db() as db:
        videos = db.query(Video).filter(Video.user_id == g.user_id).order_by(Video.upload_time.asc()).all()
        return jsonify({"status": "success", "videos": [_history_row(v) for v in videos]})


@api_bp.route("/analysis/<int:video_id>", methods=["GET"])
@auth_required
def get_analysis(video_id):
    with get_db() as db:
        video = db.query(Video).filter(Video.id == video_id, Video.user_id == g.user_id).first()
        if not video or not video.feedbacks:
            return jsonify({"error": "Analysis not found"}), 404
        fb = sorted(video.feedbacks, key=lambda f: f.timestamp, reverse=True)[0]
        result = loads(fb.results_json, {})
        result.update(video_id=video.id, filename=video.filename, confirmed_stroke=video.confirmed_stroke,
                      upload_time=(video.upload_time.isoformat() + "Z") if video.upload_time else None,
                      recorded_at=(video.recorded_at.isoformat() + "Z") if video.recorded_at else None)
        if not (result.get("watch") or {}).get("probabilities"):
            late = _late_watch(db, video, result)
            if late:
                result["watch"] = late
        return jsonify(result)


def _late_watch(db, video, result):
    """The watch synced after this video was analysed: show its view and, if it disagrees, suggest re-analysing."""
    from sensing.wrist_motion import fuse_with_video
    from services import watch_motion
    try:
        ev = watch_motion.evidence_for_video(db, video.user_id, video.recorded_at, video.duration_s, video.swim_session_id)
    except Exception:
        traceback.print_exc()
        return None
    if not ev or not ev.get("probabilities"):
        return ev
    probs = ((result.get("classification") or {}).get("video") or {}).get("probabilities") \
        or (result.get("classification") or {}).get("probabilities") or {}
    fused = fuse_with_video(probs, ev)
    ev.update(fused=fused, arrived_after_analysis=True)
    if fused and fused["stroke"] != result.get("stroke") and result.get("stroke_source") != "user" \
            and fused["confidence"] >= 0.6:
        ev["suggests"] = fused["stroke"]
    return ev


@api_bp.route("/videos/<int:video_id>", methods=["DELETE"])
@auth_required
def delete_video(video_id):
    """Right to erasure: removes the record, the stored upload and the annotated frames."""
    with get_db() as db:
        video = db.query(Video).filter(Video.id == video_id, Video.user_id == g.user_id).first()
        if not video:
            return jsonify({"error": "Video not found"}), 404
        for fb in video.feedbacks:
            aid = (loads(fb.results_json, {}) or {}).get("analysis_id")
            if aid:
                frame_dir = STATIC_DIR / "feedback_frames" / aid
                for p in frame_dir.glob("*"):
                    p.unlink(missing_ok=True)
                if frame_dir.exists():
                    frame_dir.rmdir()
        if video.stored_filename:
            (UPLOAD_DIR / video.stored_filename).unlink(missing_ok=True)
        db.query(UserDrillProgress).filter(UserDrillProgress.video_id == video.id).update({"video_id": None})
        db.delete(video)
        db.commit()
    return jsonify({"status": "deleted"})


@api_bp.route("/analysis/<int:video_id>/stroke", methods=["POST"])
@auth_required
def confirm_stroke(video_id):
    """The user confirms or corrects the stroke.

    The label is stored as training data for the stroke classifiers
    (models/train_stroke_video.py and train_stroke_clip.py pick up every confirmed upload). If the stroke
    differs from the analysed one, the stored upload is re-analysed with that
    stroke so the biomechanics are compared with the right expert reference.
    """
    data = request.get_json(silent=True) or {}
    stroke = (data.get("stroke") or "").lower()
    if stroke not in ("freestyle", "breaststroke", "butterfly"):
        return jsonify({"error": "Choose freestyle, breaststroke or butterfly"}), 400
    with get_db() as db:
        video = db.query(Video).filter(Video.id == video_id, Video.user_id == g.user_id).first()
        if not video:
            return jsonify({"error": "Video not found"}), 404
        video.confirmed_stroke = stroke
        db.commit()
        needs_rerun = stroke != video.stroke_type
        original, stored = video.filename, video.stored_filename
        drills = _drill_dicts(db)
    if not needs_rerun:
        return jsonify({"status": "confirmed", "stroke": stroke})
    path = UPLOAD_DIR / (stored or "")
    if not stored or not path.exists():
        return jsonify({"status": "confirmed", "stroke": stroke,
                        "warning": "The original upload is no longer stored, so it can't be re-analysed."})
    job_id = uuid.uuid4().hex
    with _jobs_lock:
        _jobs[job_id] = {"status": "running", "stage": "Queued", "stage_progress": 0, "user_id": g.user_id,
                         "filename": original, "created": datetime.utcnow().isoformat()}
    _executor.submit(_run_analysis, job_id, g.user_id, original, stored, path, stroke, drills, video_id)
    return jsonify({"status": "reanalysing", "stroke": stroke, "job_id": job_id}), 202


# ---------------------------------------------------------------------------
# Drills
# ---------------------------------------------------------------------------
def drill_to_dict(drill):
    return {
        "id": drill.id,
        "name": drill.name,
        "description": drill.description,
        "reps": drill.reps,
        "videoUrl": f"/api/videos/drills/{drill.video_url}" if drill.video_url else None,
        "priority": drill.priority,
        "tags": drill.tags,
        "strokes": drill.strokes,
        "focus": drill.focus,
    }


@api_bp.route("/get_drills", methods=["GET"])
@auth_required
def get_drills():
    video_id = request.args.get("video_id", type=int)
    with get_db() as db:
        q = db.query(Video).filter(Video.user_id == g.user_id)
        video = q.filter(Video.id == video_id).first() if video_id else q.order_by(Video.upload_time.desc()).first()
        recommended, source = [], None
        if video and video.feedbacks:
            fb = sorted(video.feedbacks, key=lambda f: f.timestamp, reverse=True)[0]
            recommended = (loads(fb.results_json, {}) or {}).get("drills", [])
            source = {"video_id": video.id, "filename": video.filename, "stroke": video.stroke_type,
                      "upload_time": (video.upload_time.isoformat() + "Z") if video.upload_time else None}
        done = {p.drill_id for p in db.query(UserDrillProgress).filter(UserDrillProgress.user_id == g.user_id,
                                                                      UserDrillProgress.completed.is_(True)).all()}
        library = _drill_dicts(db)
        for d in recommended + library:
            d["completed"] = d["id"] in done
        return jsonify({"recommended": recommended, "drills": library, "source": source})


@api_bp.route("/complete_drill", methods=["POST"])
@auth_required
def complete_drill():
    data = request.get_json(silent=True) or {}
    drill_id, video_id = data.get("drill_id"), data.get("video_id")
    completed = bool(data.get("completed", True))
    with get_db() as db:
        if not db.get(Drill, drill_id):
            return jsonify({"error": "Drill not found"}), 404
        rows = db.query(UserDrillProgress).filter(UserDrillProgress.user_id == g.user_id,
                                                  UserDrillProgress.drill_id == drill_id).all()
        if completed and not rows:
            db.add(UserDrillProgress(user_id=g.user_id, drill_id=drill_id, video_id=video_id, completed=True,
                                     completed_at=datetime.utcnow()))
        elif not completed:
            for r in rows:
                db.delete(r)
        db.commit()
    return jsonify({"status": "success", "completed": completed})


# ---------------------------------------------------------------------------
# System & media
# ---------------------------------------------------------------------------
@api_bp.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


@api_bp.route("/models", methods=["GET"])
def models_info():
    from services.swimcoach import get_coach
    coach = get_coach()
    info = coach.classifier.info()
    info["global_joint_importance"] = coach.classifier.joint_importance[:10]
    info["clip"] = None
    if coach.clip is not None:
        info["clip"] = {"mode": "trained probe" if coach.clip.probe.trained else "zero-shot", **coach.clip.probe.meta}
    info["video"] = coach.video.meta if coach.video is not None else None
    from services import watch_motion
    info["wrist"] = watch_motion.model_info()   # stroke style from watch motion
    info["reference_strokes"] = {k: {"frames": v.get("_frames"), "rhythm": v.get("_rhythm")}
                                 for k, v in coach.reference.items()}
    return jsonify(info)


@api_bp.route("/media/<path:path>")
def serve_media(path):
    return send_from_directory(STATIC_DIR, path)


@api_bp.route("/videos/drills/<path:filename>")
def serve_drill_video(filename):
    for d in DRILL_VIDEO_DIRS:
        if (Path(d) / filename).is_file():
            return send_from_directory(d, filename, conditional=True)
    return jsonify({"error": "Drill video not found"}), 404


@api_bp.errorhandler(400)
def bad_request(e):
    return jsonify({"error": getattr(e, "description", "Bad request")}), 400
