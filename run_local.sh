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
echo "[3/8] Checking Python 3.11 installation..." | tee -a "$LOG_FILE"
if command -v python3 >/dev/null 2>&1; then
    PY_VER=$(python3 --version 2>&1)
    echo "✅ Python version detected: $PY_VER" | tee -a "$LOG_FILE"
    if [[ "$PY_VER" != *"3.11"* ]]; then
        echo "⚠️ Python 3.11 not detected. Please install Python 3.11 manually." | tee -a "$LOG_FILE"
        exit 1
    fi
else
    echo "❌ Python not found. Please install Python 3.11 manually." | tee -a "$LOG_FILE"
    exit 1
fi
echo

# -------------------------------
# Step 4: Check PostgreSQL
# -------------------------------
echo "[4/8] Checking PostgreSQL installation..." | tee -a "$LOG_FILE"
if command -v psql >/dev/null 2>&1; then
    echo "✅ PostgreSQL already installed." | tee -a "$LOG_FILE"
else
    echo "⚠️ PostgreSQL not found. Please install PostgreSQL manually." | tee -a "$LOG_FILE"
    exit 1
fi
echo

# -------------------------------
# Step 5: Install Python Requirements
# -------------------------------
echo "[5/8] Installing required Python packages..." | tee -a "$LOG_FILE"
cd backend || exit
python3 -m ensurepip --upgrade
python3 -m pip install --upgrade pip setuptools wheel
python3 -m pip install -r requirements.txt
cd .. || exit
echo "✅ Python packages installed." >> "$LOG_FILE"
echo

# -------------------------------
# Step 6: Initialize Database + Mock Data
# -------------------------------
echo "[6/8] Initializing database and inserting mock data..." | tee -a "$LOG_FILE"
cd backend/db || exit
python3 setup_db.py
cd ../.. || exit
echo "✅ Database setup complete." >> "$LOG_FILE"
echo

# -------------------------------
# Step 7: Start Backend
# -------------------------------
echo "[7/8] Starting backend server..." | tee -a "$LOG_FILE"
cd backend || exit
python3 main.py &
BACKEND_PID=$!
cd .. || exit

# Wait for backend to be up on port 5000
echo "Waiting for backend to start on port 5000..."
while ! nc -z localhost 5000; do
    sleep 2
done
echo "✅ Backend is up!" | tee -a "$LOG_FILE"
echo "✅ Backend started." >> "$LOG_FILE"
echo

# -------------------------------
# Step 8: Start Frontend
# -------------------------------
echo "[8/8] Starting frontend (web-client)..." | tee -a "$LOG_FILE"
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
