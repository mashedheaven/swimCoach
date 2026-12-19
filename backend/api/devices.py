"""Phone and watch support.

Pairing (TV-style device flow, so nobody types a password on a watch):
    POST /api/device/code   {platform, device_name}         → {device_id, poll_secret, code, expires_in}
    POST /api/device/link   {code}            (signed in)   → links the waiting device to your account
    POST /api/device/token  {device_id, poll_secret}        → 202 pending | 200 {token, user} | 410 expired
    GET  /api/devices                         (signed in)   → linked devices
    DELETE /api/devices/<id>                  (signed in)   → unlink
    DELETE /api/device                        (device token) → a watch unlinks itself

Watch data:
    POST /api/swim_sessions                   (signed in)   → store a pool swim recorded on the watch, optionally
                                                              with the wrist's motion ("motion", see
                                                              sensing/wrist_motion.decode_payload), which is
                                                              classified into a style timeline + stroke rate
    GET  /api/swim_sessions                   (signed in)   → history
    DELETE /api/swim_sessions/<id>            (signed in)   → delete a swim and its motion recording
    GET  /api/watch/summary                   (signed in)   → what the watch face shows: latest score,
                                                              stroke, top cue, drill, this week's totals
"""

import json
import secrets
import traceback
from datetime import datetime, timedelta

from flask import Blueprint, g, jsonify, request

from api.endpoints import auth_required, make_device_token, user_payload
from db.database import DeviceLink, Feedback, SwimSession, User, Video, get_db, loads
from services import watch_motion

devices_bp = Blueprint("devices", __name__, url_prefix="/api")

CODE_TTL = timedelta(minutes=10)
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # no 0/O, 1/I
PLATFORMS = {"apple_watch", "wear_os", "ios", "android"}


def _new_code(db) -> str:
    while True:
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
        clash = db.query(DeviceLink).filter(DeviceLink.code == code, DeviceLink.user_id.is_(None),
                                            DeviceLink.created_at > datetime.utcnow() - CODE_TTL).first()
        if not clash:
            return code


def _iso(dt):
    return (dt.isoformat() + "Z") if dt else None


# ---------------------------------------------------------------- pairing
@devices_bp.route("/device/code", methods=["POST"])
def device_code():
    body = request.get_json(silent=True) or {}
    platform = (body.get("platform") or "").lower()
    if platform not in PLATFORMS:
        return jsonify({"error": f"platform must be one of {sorted(PLATFORMS)}"}), 400
    with get_db() as db:
        link = DeviceLink(device_id=secrets.token_urlsafe(16), poll_secret=secrets.token_urlsafe(24),
                          code=_new_code(db), platform=platform,
                          device_name=(body.get("device_name") or platform.replace("_", " ").title())[:60])
        db.add(link)
        db.commit()
        return jsonify({"device_id": link.device_id, "poll_secret": link.poll_secret, "code": link.code,
                        "expires_in": int(CODE_TTL.total_seconds()), "interval": 3})


@devices_bp.route("/device/link", methods=["POST"])
@auth_required
def device_link():
    code = ((request.get_json(silent=True) or {}).get("code") or "").upper().replace(" ", "").replace("-", "")
    if len(code) != 6:
        return jsonify({"error": "Enter the 6-character code shown on your watch"}), 400
    with get_db() as db:
        link = db.query(DeviceLink).filter(DeviceLink.code == code, DeviceLink.user_id.is_(None),
                                           DeviceLink.revoked.is_(False)).order_by(DeviceLink.id.desc()).first()
        if not link or link.created_at < datetime.utcnow() - CODE_TTL:
            return jsonify({"error": "That code is wrong or has expired. Get a new one on the watch."}), 404
        link.user_id, link.linked_at = g.user_id, datetime.utcnow()
        db.commit()
        return jsonify({"status": "linked", "device": {"id": link.id, "name": link.device_name, "platform": link.platform}})


@devices_bp.route("/device/token", methods=["POST"])
def device_token():
    body = request.get_json(silent=True) or {}
    with get_db() as db:
        link = db.query(DeviceLink).filter(DeviceLink.device_id == body.get("device_id")).first()
        if not link or not secrets.compare_digest(link.poll_secret or "", body.get("poll_secret") or ""):
            return jsonify({"error": "Unknown device"}), 404
        if link.revoked:
            return jsonify({"error": "This device was unlinked"}), 410
        if link.user_id is None:
            if link.created_at < datetime.utcnow() - CODE_TTL:
                return jsonify({"status": "expired", "error": "Code expired, request a new one"}), 410
            return jsonify({"status": "pending"}), 202
        user = db.get(User, link.user_id)
        link.code = None          # one-time: the code can't be reused once collected
        link.last_seen = datetime.utcnow()
        db.commit()
        return jsonify({"status": "linked", "token": make_device_token(user.id, link.device_id), "user": user_payload(user)})


@devices_bp.route("/devices", methods=["GET"])
@auth_required
def list_devices():
    with get_db() as db:
        rows = db.query(DeviceLink).filter(DeviceLink.user_id == g.user_id, DeviceLink.revoked.is_(False)) \
                 .order_by(DeviceLink.linked_at.desc()).all()
        return jsonify({"devices": [{"id": d.id, "name": d.device_name, "platform": d.platform,
                                     "linked_at": _iso(d.linked_at), "last_seen": _iso(d.last_seen)} for d in rows]})


@devices_bp.route("/devices/<int:link_id>", methods=["DELETE"])
@auth_required
def unlink_device(link_id):
    with get_db() as db:
        d = db.get(DeviceLink, link_id)
        if not d or d.user_id != g.user_id:
            return jsonify({"error": "Not found"}), 404
        d.revoked = True
        db.commit()
        return jsonify({"status": "unlinked"})


@devices_bp.route("/device", methods=["DELETE"])
@auth_required
def unlink_self():
    """"Unlink" on the watch: revoke the link its own token belongs to, so the phone stops listing it."""
    if not g.device_id:
        return jsonify({"error": "Only a linked device can unlink itself"}), 400
    with get_db() as db:
        d = db.query(DeviceLink).filter(DeviceLink.device_id == g.device_id, DeviceLink.user_id == g.user_id).first()
        if d:
            d.revoked = True
            db.commit()
        return jsonify({"status": "unlinked"})


# ---------------------------------------------------------------- swim sessions
def _num(v, kind=float):
    try:
        return kind(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def _session_dict(s: SwimSession):
    return {"id": s.id, "client_id": s.client_id, "source": s.source, "started_at": _iso(s.started_at),
            "duration_s": s.duration_s, "distance_m": s.distance_m, "pool_length_m": s.pool_length_m,
            "laps": s.laps, "strokes": s.strokes, "avg_hr": s.avg_hr, "max_hr": s.max_hr, "calories": s.calories,
            "stroke_style": s.stroke_style, "laps_detail": loads(s.laps_json, []),
            # Unrounded: the apps round for display, and rounding here first made the phone show 0:41 for a
            # swim the watch showed as 0:40 (40.45 → 40.5 → 41).
            "pace_per_100m_s": s.duration_s / s.distance_m * 100 if s.distance_m and s.duration_s else None,
            "strokes_per_lap": s.strokes / s.laps if s.strokes and s.laps else None,
            # style timeline / stroke rate from the wrist's accelerometer + gyroscope (None if not recorded)
            "motion": loads(s.motion_json, None), "motion_style": s.motion_style}


@devices_bp.route("/swim_sessions", methods=["POST"])
@auth_required
def add_swim_session():
    b = request.get_json(silent=True) or {}
    duration = _num(b.get("duration_s"))
    if not duration or duration <= 0:
        return jsonify({"error": "duration_s is required"}), 400
    started = watch_motion.to_utc_naive(b.get("started_at")) or datetime.utcnow() - timedelta(seconds=duration)
    laps_detail = b.get("laps_detail") if isinstance(b.get("laps_detail"), list) else []
    with get_db() as db:
        client_id = (b.get("client_id") or "")[:64] or None
        if client_id:
            dup = db.query(SwimSession).filter(SwimSession.user_id == g.user_id, SwimSession.client_id == client_id).first()
            if dup:   # watches retry uploads when offline; never store a swim twice
                return jsonify({"status": "duplicate", "session": _session_dict(dup)})
        s = SwimSession(user_id=g.user_id, client_id=client_id, source=(b.get("source") or "watch")[:20],
                        started_at=started, duration_s=duration, distance_m=_num(b.get("distance_m")),
                        pool_length_m=_num(b.get("pool_length_m")), laps=_num(b.get("laps"), int),
                        strokes=_num(b.get("strokes"), int), avg_hr=_num(b.get("avg_hr")), max_hr=_num(b.get("max_hr")),
                        calories=_num(b.get("calories")), stroke_style=(b.get("stroke_style") or None),
                        laps_json=json.dumps(laps_detail[:500]))
        db.add(s)
        db.commit()
        out = {"status": "success"}
        if isinstance(b.get("motion"), dict):
            # The swim itself is already saved: a motion problem must never cost the swimmer their swim.
            try:
                watch_motion.process_motion(s, b["motion"])
                out["linked_videos"] = watch_motion.link_videos(db, s)
                db.commit()
            except Exception as e:
                watch_motion.delete_motion(s)
                db.rollback()
                if isinstance(e, (ValueError, RuntimeError)):
                    out["motion_error"] = str(e)
                else:
                    traceback.print_exc()
                    out["motion_error"] = f"Couldn't read the motion data ({type(e).__name__})"
            db.refresh(s)
        out["session"] = _session_dict(s)
        return jsonify(out), 201


@devices_bp.route("/swim_sessions", methods=["GET"])
@auth_required
def list_swim_sessions():
    with get_db() as db:
        rows = db.query(SwimSession).filter(SwimSession.user_id == g.user_id) \
                 .order_by(SwimSession.started_at.desc()).limit(200).all()
        return jsonify({"sessions": [_session_dict(s) for s in rows]})


@devices_bp.route("/swim_sessions/<int:session_id>", methods=["DELETE"])
@auth_required
def delete_swim_session(session_id):
    """Right to erasure: the swim, its wrist-motion recording, and its links to videos."""
    with get_db() as db:
        s = db.query(SwimSession).filter(SwimSession.id == session_id, SwimSession.user_id == g.user_id).first()
        if not s:
            return jsonify({"error": "Swim not found"}), 404
        watch_motion.delete_motion(s)
        db.query(Video).filter(Video.swim_session_id == s.id).update({"swim_session_id": None})
        db.delete(s)
        db.commit()
    return jsonify({"status": "deleted"})


@devices_bp.route("/watch/summary", methods=["GET"])
@auth_required
def watch_summary():
    with get_db() as db:
        user = db.get(User, g.user_id)
        latest = None
        v = db.query(Video).filter(Video.user_id == g.user_id).order_by(Video.upload_time.desc()).first()
        if v and v.feedbacks:
            fb = sorted(v.feedbacks, key=lambda f: f.timestamp or datetime.min)[-1]
            res = loads(fb.results_json, {})
            cues = loads(fb.suggestions, []) or []
            drills = res.get("drills") or []
            latest = {"video_id": v.id, "stroke": v.confirmed_stroke or v.stroke_type, "score": fb.score,
                      "skill_level": fb.skill_level, "date": _iso(v.upload_time),
                      "stroke_rate": fb.stroke_rate, "top_cue": cues[0] if cues else None,
                      "drill": {"name": drills[0].get("name"), "reps": drills[0].get("reps"),
                                "focus": drills[0].get("focus")} if drills else None}
        week_ago = datetime.utcnow() - timedelta(days=7)
        week = db.query(SwimSession).filter(SwimSession.user_id == g.user_id, SwimSession.started_at >= week_ago).all()
        last = db.query(SwimSession).filter(SwimSession.user_id == g.user_id).order_by(SwimSession.started_at.desc()).first()
        return jsonify({
            "user": {"name": user.name},
            "latest_analysis": latest,
            "week": {"sessions": len(week), "distance_m": sum(s.distance_m or 0 for s in week),
                     "duration_s": sum(s.duration_s or 0 for s in week)},
            "last_swim": _session_dict(last) if last else None,
        })
