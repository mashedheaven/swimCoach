from sqlalchemy import create_engine
from sqlalchemy_utils import database_exists, create_database
import os
import sys
# Add backend folder to Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import Base, engine, init_db, SessionLocal, User, Video, Preprocessing, Prediction, Feedback, Drill, UserDrillProgress
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash

DB_NAME = "swimsensei"
DB_URL = f"postgresql+psycopg2://postgres:admin@localhost:5432/{DB_NAME}"

# --- Create database if missing ---
if not database_exists(DB_URL):
    create_database(DB_URL)
    print(f"Database {DB_NAME} created.")
else:
    print(f"Database {DB_NAME} already exists.")

# --- Initialize tables ---
init_db(drop_first=True)

# --- Insert mock data ---
db = SessionLocal()

# Users
default_password = "Test1234"
users = [
    User(name="Default User", email="test@example.com", password_hash=generate_password_hash(default_password)),
    User(name="Alice", email="alice@example.com", password_hash=generate_password_hash("alicepass")),
    User(name="Bob", email="bob@example.com", password_hash=generate_password_hash("bobpass")),
    User(name="Charlie", email="charlie@example.com", password_hash=generate_password_hash("charliepass")),
]
db.add_all(users)
db.commit()
for user in users:
    db.refresh(user)

# Videos
videos = [
    Video(user_id=users[0].id, filename="default_freestyle.mp4", stroke_type="Freestyle"),
    Video(user_id=users[1].id, filename="alice_backstroke.mp4", stroke_type="Backstroke"),
    Video(user_id=users[2].id, filename="bob_butterfly.mp4", stroke_type="Butterfly"),
    Video(user_id=users[3].id, filename="charlie_breaststroke.mp4", stroke_type="Breaststroke"),
]
db.add_all(videos)
db.commit()
for video in videos:
    db.refresh(video)

# Preprocessing
db.add_all([Preprocessing(video_id=v.id, num_frames=300 + i*50, width=1920, height=1080) for i, v in enumerate(videos)])
db.commit()

# Predictions
db.add_all([Prediction(video_id=v.id, predicted_stroke=v.stroke_type, model_results_json=f'{{"confidence": {0.85 + i*0.03}}}') for i, v in enumerate(videos)])
db.commit()

# Feedback
db.add_all([Feedback(video_id=v.id, stroke_detected=v.stroke_type, suggestions='["Good form","Keep practicing"]', score=8.0+i, stroke_efficiency=0.7+i*0.05, consistency=0.75+i*0.05, speed=1.0+i*0.1) for i, v in enumerate(videos)])
db.commit()

# Drills
drills = [
    Drill(name="Kickboard Flutter Kick", description="Use a kickboard and practice flutter kicks for 25m focusing on steady rhythm.", reps="4x25m", video_url="/public/drills/flutter_kick.mp4", priority=1),
    Drill(name="Single Arm Freestyle", description="Swim freestyle using only one arm at a time to improve balance and rotation.", reps="3x50m", video_url="/public/drills/single_arm.mp4", priority=2),
    Drill(name="Catch-Up Drill", description="Pause one hand in front while the other completes a full stroke.", reps="4x50m", video_url="/public/drills/catch_up.mp4", priority=3),
    Drill(name="Sculling", description="Small hand movements in front to feel water pressure and improve catch.", reps="3x25m", video_url="/public/drills/sculling.mp4", priority=4),
]
db.add_all(drills)
db.commit()
for drill in drills:
    db.refresh(drill)

# User Drill Progress
progress_records = []
for user in users:
    for drill in drills:
        user_videos = [v for v in videos if v.user_id == user.id]
        video = user_videos[0] if user_videos else None
        if video:
            progress_records.append(UserDrillProgress(user_id=user.id, drill_id=drill.id, video_id=video.id, completed_at=datetime.utcnow() - timedelta(days=drill.priority)))

db.add_all(progress_records)
db.commit()
db.close()

print(f"Mock database setup complete! Default user: test@example.com / {default_password}")
