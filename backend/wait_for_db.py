# backend/wait_for_db.py
import time
import os
from pathlib import Path

# For SQLite, check if the database file directory is accessible
DB_DIR = os.environ.get("DB_DIR", os.path.join(os.path.dirname(__file__), "db"))

max_retries = 5
retry_count = 0

while retry_count < max_retries:
    try:
        # Ensure the database directory exists
        Path(DB_DIR).mkdir(parents=True, exist_ok=True)
        # Check if we can write to the directory
        test_file = os.path.join(DB_DIR, ".db_write_test")
        with open(test_file, 'w') as f:
            f.write("test")
        os.remove(test_file)
        print("Database directory is ready!")
        break
    except (OSError, IOError) as e:
        retry_count += 1
        print(f"Waiting for database directory... (attempt {retry_count}/{max_retries})")
        time.sleep(1)

if retry_count >= max_retries:
    print("Warning: Could not verify database directory access, but continuing...")

