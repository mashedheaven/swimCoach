from sqlalchemy import create_engine, Column, Integer, String, Float, ForeignKey, TIMESTAMP, Text, Boolean
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from datetime import datetime
from contextlib import contextmanager
import os

# --- SQLite connection (for local development) ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "swimsensei.db")
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(DATABASE_URL, echo=False, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# ---------------- Models ----------------
class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    email = Column(String, unique=True, index=True)
    password_hash = Column(String)
    videos = relationship("Video", back_populates="user")
    drill_progress = relationship("UserDrillProgress", back_populates="user")

class Video(Base):
    __tablename__ = "videos"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    filename = Column(String)
    stroke_type = Column(String)
    upload_time = Column(TIMESTAMP, default=datetime.utcnow)
    user = relationship("User", back_populates="videos")
    preprocessing = relationship("Preprocessing", back_populates="video")
    predictions = relationship("Prediction", back_populates="video")
    feedbacks = relationship("Feedback", back_populates="video", cascade="all, delete-orphan")
    drill_progress = relationship("UserDrillProgress", back_populates="video")

class Preprocessing(Base):
    __tablename__ = "preprocessing"
    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id"))
    num_frames = Column(Integer)
    width = Column(Integer)
    height = Column(Integer)
    timestamp = Column(TIMESTAMP, default=datetime.utcnow)
    video = relationship("Video", back_populates="preprocessing")

class Prediction(Base):
    __tablename__ = "prediction"
    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id"))
    predicted_stroke = Column(String)
    model_results_json = Column(Text)
    timestamp = Column(TIMESTAMP, default=datetime.utcnow)
    video = relationship("Video", back_populates="predictions")

class Feedback(Base):
    __tablename__ = "feedback"
    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id"))
    stroke_detected = Column(String)
    suggestions = Column(Text)
    score = Column(Float)
    stroke_efficiency = Column(Float, default=0.0)
    consistency = Column(Float, default=0.0)
    speed = Column(Float, default=0.0)
    timestamp = Column(TIMESTAMP, default=datetime.utcnow)
    video = relationship("Video", back_populates="feedbacks")

class Drill(Base):
    __tablename__ = "drills"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    description = Column(Text)
    reps = Column(String)
    video_url = Column(String)
    priority = Column(Integer, default=0)
    user_progress = relationship("UserDrillProgress", back_populates="drill")

class UserDrillProgress(Base):
    __tablename__ = "user_drill_progress"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    drill_id = Column(Integer, ForeignKey("drills.id"))
    video_id = Column(Integer, ForeignKey("videos.id"), nullable=True)
    completed = Column(Boolean, default=False)
    completed_at = Column(TIMESTAMP, default=datetime.utcnow)

    user = relationship("User", back_populates="drill_progress")
    drill = relationship("Drill", back_populates="user_progress")
    video = relationship("Video", back_populates="drill_progress")

# ---------------- Helpers ----------------
def init_db(drop_first=False):
    """Initialize tables (optionally drop first)."""
    if drop_first:
        Base.metadata.drop_all(bind=engine)
        print("Tables dropped.")
    Base.metadata.create_all(bind=engine)
    print("Tables created.")

@contextmanager
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
