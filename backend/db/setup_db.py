"""Reset the local SQLite database and create a demo account.

Usage:  cd backend && venv/bin/python db/setup_db.py
Demo login: test@example.com / Test1234 (no fake analyses are inserted – upload a
video to create real ones).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from werkzeug.security import generate_password_hash  # noqa: E402

from db.database import DB_PATH, SessionLocal, User, init_db  # noqa: E402

DEMO_EMAIL, DEMO_PASSWORD = "test@example.com", "Test1234"

if __name__ == "__main__":
    print(f"Resetting database at {DB_PATH}")
    init_db(drop_first=True)
    db = SessionLocal()
    db.add(User(name="Alex", email=DEMO_EMAIL, password_hash=generate_password_hash(DEMO_PASSWORD)))
    db.commit()
    db.close()
    print(f"Done. Demo user: {DEMO_EMAIL} / {DEMO_PASSWORD}")
