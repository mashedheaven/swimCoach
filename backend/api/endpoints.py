# backend/api/endpoints.py
from flask import Blueprint, request, jsonify
from db.database import get_db, User 
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from pathlib import Path
from datetime import datetime
import json
from flask import jsonify
from flask_cors import cross_origin
import os
from flask import send_from_directory

from db.database import get_db, Video, Feedback
from services.swimcoach import coach  # mock or real coach instance
from db.database import Drill


api_bp = Blueprint("api", __name__, url_prefix="/api")  # url_prefix important

UPLOAD_FOLDER = Path(__file__).resolve().parents[1] / "uploads"
UPLOAD_FOLDER.mkdir(exist_ok=True)
BASE_DIR = Path(__file__).resolve().parents[1]  # backend/
VIDEO_FOLDER = os.path.abspath(os.path.join(BASE_DIR, "videos", "drills"))
print("VIDEO_FOLDER:", VIDEO_FOLDER)


def safe_json_loads(s):
    """Safely parse a JSON string, return empty list if invalid or None."""
    try:
        return json.loads(s) if s and s.strip() else []
    except (TypeError, json.JSONDecodeError):
        return []


# --- Helper to save video record ---
def save_video_record(db, user_id, filename, stroke):
    new_video = Video(
        user_id=user_id,
        filename=filename,
        stroke_type=stroke,
        upload_time=datetime.utcnow()
    )
    db.add(new_video)
    db.commit()
    db.refresh(new_video)
    return new_video.id


# -----------------------------
# Signup
# -----------------------------
@api_bp.route("/signup", methods=["POST"])
def signup():
    data = request.json
    name = data.get("name")
    email = data.get("email")
    password = data.get("password")

    if not name or not email or not password:
        return jsonify({"error": "Name, email, and password are required"}), 400

    with get_db() as db:
        if db.query(User).filter(User.email == email).first():
            return jsonify({"error": "User already exists"}), 400

        user = User(
            name=name,
            email=email,
            password_hash=generate_password_hash(password)
        )
        db.add(user)
        db.commit()

    return jsonify({"message": "User created successfully"}), 201


# -----------------------------
# Login
# -----------------------------
@api_bp.route("/login", methods=["POST"])
def login():
    data = request.json
    email = data.get("email")
    password = data.get("password")

    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400

    with get_db() as db:
        user = db.query(User).filter(User.email == email).first()
        if not user or not check_password_hash(user.password_hash, password):
            return jsonify({"error": "Invalid email or password"}), 401

    return jsonify({"message": "Login successful", "name": user.name, "email": user.email}), 200


# -----------------------------
# Forgot Password (mock)
# -----------------------------
@api_bp.route("/forgot-password", methods=["POST"])
def forgot_password():
    data = request.json
    email = data.get("email")

    if not email:
        return jsonify({"error": "Email is required"}), 400

    with get_db() as db:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            return jsonify({"error": "Email not found"}), 404

    # Mock password reset link (replace with real email service later)
    reset_link = f"http://localhost:3000/reset-password?email={email}"
    return jsonify({"message": "Password reset link sent", "link": reset_link}), 200

@api_bp.route('/reset-password', methods=['POST'])
def reset_password():
    data = request.get_json()
    email = data.get('email')
    new_password = data.get('password')

    if not email or not new_password:
        return jsonify({"error": "Email and new password required"}), 400

    with get_db() as db:
        user = db.query(User).filter_by(email=email).first()
        if not user:
            return jsonify({"error": "User not found"}), 404

        # Update the password
        user.password_hash = generate_password_hash(new_password)
        # Optionally clear reset token
        user.reset_token = None
        db.commit()

    return jsonify({"message": "Password reset successful"}), 200

# --- Upload + Full pipeline ---
@api_bp.route("/upload", methods=["POST"])
def upload_video():
    if "file" not in request.files:
        return jsonify({"error": "No file part"}), 400
    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No selected file"}), 400

    filename = secure_filename(file.filename)
    filepath = UPLOAD_FOLDER / filename
    file.save(filepath)

    try:
        stroke = request.form.get("stroke", "freestyle")  # default stroke
        results = coach.process_video(str(filepath))
        detected_stroke = results.get("stroke", stroke)

        # Make visualFeedback URLs absolute
        base_url = request.host_url.rstrip("/")
        if "visualFeedback" in results:
            results["visualFeedback"] = [
                f"{base_url}/{path}" for path in results["visualFeedback"]
            ]

        with get_db() as db:
            video_id = save_video_record(db, user_id=1, filename=filename, stroke=detected_stroke)

            if "feedback" in results:
                new_feedback = Feedback(
                    video_id=video_id,
                    stroke_detected=detected_stroke,
                    suggestions=json.dumps(results.get("feedback", {}).get("suggestions", [])),
                    score=results.get("feedback", {}).get("score", 0),
                    timestamp=datetime.utcnow()
                )
                db.add(new_feedback)
                db.commit()

        return jsonify({
            "status": "success",
            "filename": filename,
            "results": results
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# --- Preprocessing only ---
@api_bp.route("/preprocess", methods=["POST"])
def preprocess_only():
    if "file" not in request.files:
        return jsonify({"error": "No file part"}), 400

    file = request.files["file"]
    filename = secure_filename(file.filename)
    filepath = UPLOAD_FOLDER / filename
    file.save(filepath)

    try:
        # Get frame rate from request (default 5 fps)
        frame_rate = int(request.form.get("frame_rate", 5))
        
        # 🆕 Use new video processor service
        result = coach.preprocess_video_only(
            video_path=str(filepath),
            frame_rate=frame_rate
        )
        
        # Save to database
        with get_db() as db:
            save_video_record(
                db, 
                user_id=1, 
                filename=filename, 
                stroke=coach.default_stroke
            )

        return jsonify({
            "status": result['status'],
            "filename": filename,
            "num_frames": result['num_frames'],
            "frame_info": result['frame_info'],
            "frames": result.get('frames', [])[:5]  # Return first 5 frame paths as sample
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# --- Sensing only ---
@api_bp.route("/sensing", methods=["POST"])
def sensing_only():
    if "file" not in request.files:
        return jsonify({"error": "No file part"}), 400
    
    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No selected file"}), 400

    filename = secure_filename(file.filename)
    filepath = UPLOAD_FOLDER / filename
    file.save(filepath)

    try:
        # Get frame rate from request (default 5 fps)
        frame_rate = int(request.form.get("frame_rate", 5))
        
        # 🆕 Use new pose extraction service
        result = coach.extract_poses_only(
            video_path=str(filepath),
            frame_rate=frame_rate
        )
        
        # Save to database (optional)
        with get_db() as db:
            save_video_record(
                db, 
                user_id=1, 
                filename=filename, 
                stroke=coach.default_stroke
            )

        return jsonify({
            "status": result['status'],
            "filename": filename,
            "num_frames": result.get('num_frames', 0),
            "poses_detected": result.get('poses_detected', 0),
            "detection_rate": result.get('detection_rate', 0),
            "keypoints_sample": result.get('keypoints_sample', [])
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# --- Predict only ---
@api_bp.route("/predict", methods=["POST"])
def predict_only():
    file = request.files.get("file")
    if not file or file.filename == "":
        return jsonify({"error": "No selected file"}), 400

    filename = secure_filename(file.filename)
    filepath = UPLOAD_FOLDER / filename
    file.save(filepath)

    try:
        stroke = request.form.get("stroke", "freestyle")
        results = coach.process_video(str(filepath))
        predicted_stroke = results.get("stroke", stroke)

        # Save video record & feedback if desired here

        # Make visualFeedback URLs absolute
        base_url = request.host_url.rstrip("/")
        if "visualFeedback" in results:
            results["visualFeedback"] = [
                f"{base_url}/{path}" for path in results["visualFeedback"]
            ]

        return jsonify({
            "status": "success",
            "filename": filename,
            "predicted_stroke": predicted_stroke,
            "model_results": results
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# --- Feedback only ---
@api_bp.route("/feedback", methods=["POST"])
def feedback_only():
    file = request.files.get("file")
    if not file or file.filename == "":
        return jsonify({"error": "No selected file"}), 400

    filename = secure_filename(file.filename)
    filepath = UPLOAD_FOLDER / filename
    file.save(filepath)

    try:
        stroke = request.form.get("stroke", "freestyle")
        results = coach.process_video(str(filepath))
        feedback = results.get("feedback", {"message": "Good posture", "score": 0.8, "suggestions": []})

        # Save video and feedback to DB here

        return jsonify({
            "status": "success",
            "filename": filename,
            "predicted_stroke": results.get("stroke", stroke),
            "feedback": feedback
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# endpoints.py
@api_bp.route("/get_videos", methods=["GET"])
@cross_origin(origins=["http://localhost:5173"], supports_credentials=True)
def get_videos():
    with get_db() as db:
        videos = db.query(Video).all()
        history = []

        for video in videos:
            # Get latest feedback for this video
            latest_feedback = None
            if video.feedbacks:
                # Sort by timestamp descending to get the latest
                latest_feedback = sorted(video.feedbacks, key=lambda f: f.timestamp, reverse=True)[0]

            history.append({
                "video_id": video.id,
                "filename": video.filename,
                "stroke": video.stroke_type,
                "upload_time": video.upload_time.isoformat() if video.upload_time else None,
                "score": latest_feedback.score if latest_feedback else None,
                "suggestions": safe_json_loads(latest_feedback.suggestions) if latest_feedback else [],
                "metrics": {
                    "strokeEfficiency": latest_feedback.stroke_efficiency if latest_feedback else None,
                    "consistency": latest_feedback.consistency if latest_feedback else None,
                    "speed": latest_feedback.speed if latest_feedback else None
                }
            })

    return jsonify({"status": "success", "videos": history})

@api_bp.route("/get_drills", methods=["GET"])
def get_drills():
    video_id = request.args.get("video_id")
    with get_db() as db:
        feedback = None
        if video_id:
            video = db.query(Video).filter(Video.id == video_id).first()
            if video and video.feedbacks:
                feedback = sorted(video.feedbacks, key=lambda f: f.timestamp, reverse=True)[0]
        
        # Use feedback to select drills
        recommended_drills = recommend_drills(feedback, db)
        return jsonify({"drills": recommended_drills})

def recommend_drills(feedback, db):
    drills = []
    if feedback:
        # Example: select drills based on feedback metrics
        if feedback.stroke_efficiency < 80:
            drills += db.query(Drill).filter(Drill.name.ilike("%elbow%")).all()
        if feedback.consistency < 70:
            drills += db.query(Drill).filter(Drill.name.ilike("%catch%")).all()
        # Add more mappings as needed, or use feedback.suggestions to match drills
        for suggestion in safe_json_loads(feedback.suggestions):
            drills += db.query(Drill).filter(Drill.description.ilike(f"%{suggestion}%")).all()
    else:
        # Default: return all drills
        drills = db.query(Drill).all()
    # Convert to dict for JSON response
    return [drill_to_dict(d) for d in drills]

def drill_to_dict(drill):
    return {
        "id": drill.id,
        "name": drill.name,
        "description": drill.description,
        "reps": drill.reps,
        "videoUrl": drill.video_url,
        "priority": drill.priority
    }

@api_bp.route("/complete_drill", methods=["POST"])
def complete_drill():
    data = request.json
    user_id = data.get("user_id")
    drill_id = data.get("drill_id")
    video_id = data.get("video_id")

    # Here you would save to DB: user_drills(user_id, video_id, drill_id, completed=True)
    print(f"User {user_id} completed drill {drill_id} for video {video_id}")

    return jsonify({"status": "success"})


# Endpoint to serve drill videos
@api_bp.route("/videos/drills/<filename>")
@cross_origin(origins=["http://localhost:5173"], supports_credentials=True)
def serve_drill_video(filename):
    import os
    print("BASE_DIR:", BASE_DIR)
    print("VIDEO_FOLDER:", VIDEO_FOLDER)
    file_path = os.path.join(VIDEO_FOLDER, filename)
    print("Looking for file:", file_path)
    print("Exists?", os.path.exists(file_path))
    
    if not os.path.exists(file_path):
        return "File not found", 404
    return send_from_directory(VIDEO_FOLDER, filename)


# Serve static files (frame images, etc.)
@api_bp.route('/static/<path:path>')
def serve_static(path):
    print("path in endpoints.py:", path)
    return send_from_directory('static', path)

