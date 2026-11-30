#!/bin/bash

LOG_FILE="$(pwd)/setup-run.log"
echo "" > "$LOG_FILE"
echo "[$(date '+%d-%m-%Y %H:%M:%S')] Swim Sensei Setup Log" >> "$LOG_FILE"
echo "=====================" >> "$LOG_FILE"
echo

# -------------------------------
# Step 1: Check Chocolatey (skip for Unix)
# -------------------------------
echo "[1/8] Checking Chocolatey installation..." | tee -a "$LOG_FILE"
echo "⚠ Chocolatey is Windows only; skip this step." | tee -a "$LOG_FILE"
echo "✅ Chocolatey check skipped." >> "$LOG_FILE"
echo

# -------------------------------
# Step 2: Check Node.js
# -------------------------------
echo "[2/8] Checking Node.js installation..." | tee -a "$LOG_FILE"
if command -v node >/dev/null 2>&1; then
    NODE_VER=$(node --version)
    echo "✅ Node.js detected: $NODE_VER" | tee -a "$LOG_FILE"
else
    echo "❌ Node.js not found. Please install Node.js LTS manually." | tee -a "$LOG_FILE"
    exit 1
fi

if command -v npm >/dev/null 2>&1; then
    NPM_VER=$(npm --version)
    echo "✅ npm detected: $NPM_VER" | tee -a "$LOG_FILE"
else
    echo "⚠ npm not found. Please verify Node.js installation." | tee -a "$LOG_FILE"
fi
echo

# -------------------------------
# Step 3: Check Python 3.11
# -------------------------------
echo "[3/7] Checking Python 3.11 installation..." | tee -a "$LOG_FILE"
PY=$(command -v python3.11 || true)
if [ -z "$PY" ]; then
    echo "❌ python3.11 not found (TensorFlow 2.15 + MediaPipe need Python 3.11). Install it, e.g. 'brew install python@3.11'." | tee -a "$LOG_FILE"
    exit 1
fi
echo "✅ Using $PY" | tee -a "$LOG_FILE"
echo

# -------------------------------
# Step 4: Python virtual environment + requirements
# -------------------------------
echo "[4/7] Installing Python packages into backend/venv..." | tee -a "$LOG_FILE"
if [ ! -d backend/venv ]; then
    "$PY" -m venv backend/venv
fi
backend/venv/bin/python -m pip install --upgrade pip >> "$LOG_FILE" 2>&1
backend/venv/bin/python -m pip install -r backend/requirements.txt >> "$LOG_FILE" 2>&1
# mediapipe pulls in a jax build that breaks TensorFlow 2.15 imports; it is not needed
backend/venv/bin/python -m pip uninstall -y jax jaxlib >> "$LOG_FILE" 2>&1
echo "✅ Python packages installed." | tee -a "$LOG_FILE"
echo

# -------------------------------
# Step 5: Database + expert reference profiles
# -------------------------------
echo "[5/7] Preparing database and expert reference profiles..." | tee -a "$LOG_FILE"
if [ ! -f backend/db/swimsensei.db ]; then
    backend/venv/bin/python backend/db/setup_db.py | tee -a "$LOG_FILE"
fi
# The v2 stroke classifier head (models/stroke_clip_v2.json) ships with the repo; CLIP weights
# (~600 MB) download from Hugging Face on the first analysis. Retrain: models/train_stroke_clip.py
if [ ! -f models/anomaly_models.pkl ] || [ ! -f models/reference_profiles.json ]; then
    backend/venv/bin/python models/build_reference_profiles.py | tee -a "$LOG_FILE"
fi
echo

# -------------------------------
# Step 6: Start Backend
# -------------------------------
echo "[6/7] Starting backend server..." | tee -a "$LOG_FILE"
(cd backend && venv/bin/python main.py) &
BACKEND_PID=$!

echo "Waiting for backend to start on port 5001..."
until curl -s http://localhost:5001/api/health >/dev/null; do
    sleep 2
done
echo "✅ Backend is up!" | tee -a "$LOG_FILE"
echo

# -------------------------------
# Step 7: Start Frontend
# -------------------------------
echo "[7/7] Starting frontend (web-client)..." | tee -a "$LOG_FILE"
cd web-client || exit
npm install
npm run dev &
FRONTEND_PID=$!
cd .. || exit

# Open default browser
sleep 5
xdg-open "http://localhost:5173" 2>/dev/null || open "http://localhost:5173"

echo "✅ Frontend started. Browser opened." >> "$LOG_FILE"
echo

# -------------------------------
# Finish
# -------------------------------
echo "==========================================="
echo "✅ Swim Sensei setup complete!"
echo "✅ Check $LOG_FILE for full installation details."
wait $BACKEND_PID $FRONTEND_PID
