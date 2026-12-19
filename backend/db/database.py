"""SQLite persistence layer (SQLAlchemy ORM).

Tables: users, videos, feedback (one analysis per upload, full JSON kept),
drills (catalogue tagged by the technique issue each drill fixes) and
user_drill_progress (completed drills).
"""

import json
import os
from contextlib import contextmanager
from datetime import datetime

from sqlalchemy import (TIMESTAMP, Boolean, Column, Float, ForeignKey, Integer, String, Text, create_engine,
                        inspect, text)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("SWIMSENSEI_DB", os.path.join(BASE_DIR, "swimsensei.db"))
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(DATABASE_URL, echo=False, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)
Base = declarative_base()


# ---------------- Models ----------------
class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    email = Column(String, unique=True, index=True)
    password_hash = Column(String)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    videos = relationship("Video", back_populates="user", cascade="all, delete-orphan")
    drill_progress = relationship("UserDrillProgress", back_populates="user", cascade="all, delete-orphan")


class Video(Base):
    __tablename__ = "videos"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    filename = Column(String)          # original filename shown to the user
    stored_filename = Column(String)   # unique name on disk
    stroke_type = Column(String)
    confirmed_stroke = Column(String)  # stroke confirmed/corrected by the user (training label for v2)
    recorded_at = Column(TIMESTAMP, nullable=True)  # UTC start of the recording (from the app or the file's metadata)
    duration_s = Column(Float, nullable=True)
    recorded_at_source = Column(String, nullable=True)  # app | file_metadata
    swim_session_id = Column(Integer, ForeignKey("swim_sessions.id"), nullable=True)  # watch swim it was filmed during
    upload_time = Column(TIMESTAMP, default=datetime.utcnow)
    user = relationship("User", back_populates="videos")
    feedbacks = relationship("Feedback", back_populates="video", cascade="all, delete-orphan")
    drill_progress = relationship("UserDrillProgress", back_populates="video")


class Feedback(Base):
    __tablename__ = "feedback"
    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id"))
    stroke_detected = Column(String)
    suggestions = Column(Text)          # JSON list of coaching cues
    score = Column(Float)               # overall 0-100
    technique = Column(Float)           # biomechanics match 0-100
    stroke_efficiency = Column(Float)   # streamline & reach 0-100
    consistency = Column(Float)         # rhythm regularity 0-100 (NULL = not measurable)
    stroke_rate = Column(Float)         # cycles / min
    confidence = Column(Float)          # classifier confidence 0-1
    speed = Column(Float, default=0.0)  # legacy column (no metric scale in monocular video)
    skill_level = Column(String)
    results_json = Column(Text)         # full analysis payload
    timestamp = Column(TIMESTAMP, default=datetime.utcnow)
    video = relationship("Video", back_populates="feedbacks")


class Drill(Base):
    __tablename__ = "drills"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, unique=True)
    description = Column(Text)
    reps = Column(String)
    video_url = Column(String)
    priority = Column(Integer, default=0)
    tags = Column(String)     # comma separated issue tags, e.g. "catch,elbow"
    strokes = Column(String)  # comma separated strokes or "all"
    focus = Column(String)    # short coaching focus line
    user_progress = relationship("UserDrillProgress", back_populates="drill")


class DeviceLink(Base):
    """A phone or watch app linked to an account with a short pairing code (TV-style device flow)."""
    __tablename__ = "device_links"
    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String, unique=True, index=True)   # random id the device keeps
    poll_secret = Column(String)                          # only the device knows it; needed to collect the token
    code = Column(String, index=True)                     # 6-character code shown on the watch
    platform = Column(String)                             # apple_watch | wear_os | ios | android
    device_name = Column(String)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    linked_at = Column(TIMESTAMP, nullable=True)
    last_seen = Column(TIMESTAMP, nullable=True)
    revoked = Column(Boolean, default=False)


class SwimSession(Base):
    """A pool swim recorded on a watch (HealthKit on Apple Watch, Health Services on Wear OS)."""
    __tablename__ = "swim_sessions"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    client_id = Column(String, index=True)        # id generated on the watch, makes uploads idempotent
    source = Column(String)                       # apple_watch | wear_os
    started_at = Column(TIMESTAMP)
    duration_s = Column(Float)
    distance_m = Column(Float)
    pool_length_m = Column(Float)
    laps = Column(Integer)
    strokes = Column(Integer)
    avg_hr = Column(Float)
    max_hr = Column(Float)
    calories = Column(Float)
    stroke_style = Column(String)                 # dominant style if the watch reports one (Apple Watch does)
    laps_json = Column(Text)                      # [{"t": s, "duration": s, "strokes": n, "style": str}]
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    # wrist motion (accelerometer + gyroscope) recorded by the watch app, see sensing/wrist_motion.py
    motion_file = Column(String, nullable=True)   # <MOTION_DIR>/<user>/<id>.npz, relative to MOTION_DIR
    motion_json = Column(Text, nullable=True)     # style timeline, time per style, stroke rate
    motion_style = Column(String, nullable=True)  # main style the wrist motion shows


class UserDrillProgress(Base):
    __tablename__ = "user_drill_progress"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    drill_id = Column(Integer, ForeignKey("drills.id"))
    video_id = Column(Integer, ForeignKey("videos.id"), nullable=True)
    completed = Column(Boolean, default=True)
    completed_at = Column(TIMESTAMP, default=datetime.utcnow)

    user = relationship("User", back_populates="drill_progress")
    drill = relationship("Drill", back_populates="user_progress")
    video = relationship("Video", back_populates="drill_progress")


# ---------------- Drill catalogue ----------------
DRILL_CATALOGUE = [
    dict(name="Kickboard Flutter Kick", reps="4 x 25 m", video_url="flutter_kick.mp4", priority=1,
         tags="kick,body_position", strokes="freestyle",
         focus="Long legs, kick from the hips, relaxed ankles",
         description="Hold a kickboard at arm's length and flutter kick for 25 m. Keep the kick compact and continuous, "
                     "driving from the hips with only a slight knee bend."),
    dict(name="Single Arm Freestyle", reps="3 x 50 m", video_url="single_arm.mp4", priority=2,
         tags="rotation,extension,breathing", strokes="freestyle",
         focus="Rotate the body with every pull",
         description="Swim freestyle with one arm while the other rests by your side (or extended in front). "
                     "Builds balance, hip/shoulder rotation and a full-length pull."),
    dict(name="Catch-Up Drill", reps="4 x 50 m", video_url="catch_up.mp4", priority=3,
         tags="extension,catch,rhythm", strokes="freestyle",
         focus="Reach fully before each pull",
         description="Keep one hand extended in front until the other hand 'catches up' and touches it. "
                     "Lengthens the stroke and teaches a patient, high-elbow catch."),
    dict(name="Sculling", reps="3 x 25 m", video_url="sculling.mp4", priority=4,
         tags="catch,elbow", strokes="all",
         focus="Feel pressure on the forearm and palm",
         description="Lie prone with arms in front and sweep the hands in and out in small figure-8 motions. "
                     "Develops the 'feel' for the water needed for an efficient catch."),
    dict(name="Fist Drill", reps="4 x 25 m", video_url=None, priority=5,
         tags="catch,elbow", strokes="freestyle,butterfly",
         focus="Use the forearm as the paddle",
         description="Swim with closed fists. Without the hand paddle you must bend the elbow and use the forearm, "
                     "which builds an early vertical forearm (high-elbow catch)."),
    dict(name="Streamline Push & Glide", reps="6 x push-offs", video_url=None, priority=6,
         tags="streamline,body_position,head_position", strokes="all",
         focus="One long line from fingertips to toes",
         description="Push off the wall in a tight streamline (arms squeezing ears, hands stacked) and glide as far as "
                     "possible. Reinforces a horizontal, low-drag body position."),
    dict(name="Superman Side Kick", reps="4 x 25 m", video_url=None, priority=7,
         tags="head_position,body_position,core,rotation", strokes="freestyle",
         focus="Head neutral, hips at the surface",
         description="Kick on your side with the lower arm extended and head neutral, rotating to breathe. "
                     "Teaches balance and keeps the hips from sinking."),
    dict(name="Body Dolphin Wave", reps="4 x 15 m", video_url=None, priority=8,
         tags="undulation,core,kick", strokes="butterfly,breaststroke",
         focus="Wave starts at the chest, ends at the toes",
         description="With arms at your sides (or in streamline), move forward using a chest-led body wave and dolphin "
                     "kick. Develops the rhythm that powers butterfly and breaststroke."),
    dict(name="Breaststroke 2 Kicks 1 Pull", reps="4 x 25 m", video_url=None, priority=9,
         tags="kick,rhythm,streamline,timing", strokes="breaststroke",
         focus="Glide in streamline after every kick",
         description="Take one pull followed by two kicks, holding a streamline glide between kicks. "
                     "Improves kick power, timing and the pull–breathe–kick–glide sequence."),
    dict(name="Single-Arm Butterfly", reps="4 x 25 m", video_url=None, priority=10,
         tags="rhythm,catch,breathing,timing", strokes="butterfly",
         focus="Two kicks per arm cycle",
         description="Swim butterfly with one arm while the other stays extended. Lets you concentrate on the catch, "
                     "breathing and the two-kick rhythm without fatigue."),
    dict(name="Vertical Kicking", reps="4 x 30 s", video_url=None, priority=11,
         tags="kick,core", strokes="all",
         focus="Kick from the core, stay tall",
         description="In deep water, stay vertical with arms crossed and kick to keep your head above water. "
                     "Builds kick strength and core control."),
    dict(name="Stroke-Count Tempo Swims", reps="6 x 25 m", video_url=None, priority=12,
         tags="rhythm,timing,extension", strokes="all",
         focus="Same number of strokes every length",
         description="Count strokes per length and try to hold (or reduce) the count at the same pace. "
                     "Trains a consistent, efficient rhythm."),
    dict(name="Bilateral Breathing 3-5-7", reps="3 x 75 m", video_url=None, priority=13,
         tags="breathing,head_position,rotation", strokes="freestyle",
         focus="Breathe by rotating, not lifting",
         description="Breathe every 3, then 5, then 7 strokes on successive lengths. Encourages a symmetrical stroke "
                     "and a low, rotating breath."),
]


def seed_drills(db):
    """Insert or refresh the drill catalogue (idempotent, keyed by name)."""
    existing = {d.name: d for d in db.query(Drill).all()}
    for spec in DRILL_CATALOGUE:
        d = existing.get(spec["name"]) or Drill(name=spec["name"])
        for k, v in spec.items():
            setattr(d, k, v)
        db.add(d)
    db.commit()


# ---------------- Helpers ----------------
def _add_missing_columns():
    """Tiny migration: add columns introduced after a database was first created."""
    insp = inspect(engine)
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if not insp.has_table(table.name):
                continue
            have = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name not in have:
                    coltype = col.type.compile(dialect=engine.dialect)
                    conn.execute(text(f'ALTER TABLE {table.name} ADD COLUMN "{col.name}" {coltype}'))
                    print(f"🛠  Added column {table.name}.{col.name}")


def init_db(drop_first=False):
    """Initialise tables (optionally drop first) and seed the drill catalogue."""
    if drop_first:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    _add_missing_columns()
    with get_db() as db:
        seed_drills(db)


@contextmanager
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def loads(s, default=None):
    try:
        return json.loads(s) if s else default
    except (TypeError, ValueError):
        return default
