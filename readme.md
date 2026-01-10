# 🏊‍♂️ SwimSensei

**SwimSensei** is an AI-powered **Swim Coach App** that helps swimmers learn and refine their techniques — from beginners to competitive learners.

---

## 🎯 Project Overview

SwimSensei empowers swimmers to **analyze their performance** using AI-driven **video analysis**, providing:

- Personalized feedback on you swimming stroke
- Training recommendations and exercise drills
- Measurable performance metrics such as score, speed, efficiency, consistency
- Progress Tracking using Time series chart and Average, Best Performances over time
- Access to past videos and feedback

This project is part of the **MTech-AIS Pattern Recognition Systems module (Group 2, Jan 2025 Cohort, NUS-ISS)**.

### 🧠 AI Aspects Demonstrated

- **Supervised / Unsupervised Learning**  
- **Machine Learning / Deep Learning Techniques**  
- **Hybrid / Ensemble Approaches**  
- **Intelligent Sensing / Sense Making Techniques**  

---

## 👤 User Story

**Alex**, a swimmer, wants to improve their freestyle stroke.  
By uploading a short video to **SwimSensei**, Alex receives:

- Stroke correctness and body posture analysis
- Joint angles and motion insights
- Performance metrics: efficiency, speed, consistency
- Personalized drills to improve technique

---
## 📋 Upload Instructions

The Video upload might take some time depending on the size of the video, you can check the backend terminal to see the frames being processed.
---

## 📋 Prerequisites

Before running the app, ensure the following are installed:

| Component | Version / Requirement |
|-----------|----------------------|
| Python    | 3.11                 |
| Node.js + npm | ≥ 23.6.0           |
| PostgreSQL | 17 (Host: localhost, Port: 5432, User: postgres, Password: admin) |
| Git       | Installed and accessible from terminal/command prompt |

> ⚠️ **Windows Users:** Run `run_local.bat` as Administrator.
> ⚠️ **Mac/Linux Users:** Run `run_local.sh` as Administrator.

---

## ⚡ One-Click Run Instructions (Windows)

1. **Clone the Repository**
   ```bash
   git clone https://github.com/Ekta-iss/swimCoach.git
   cd swimCoach
   ```

2. **Add Pretrained Models**
   Copy 5 models and scaler.pkl, label_encoder.pkl from: 
   `FinalDeliverables-MVP-PRS-NUS-ISS-MTech-Part-Time-Jan25-Group-2 > supporting-files > models`
   Paste into:
   ```
   swimCoach/models/pretrained-models/
   ```

3. **Add Drill Videos**
   Copy 4 drill videos from:   
   `FinalDeliverables-MVP-PRS-NUS-ISS-MTech-Part-Time-Jan25-Group-2 > supporting-files > drills`
   Paste into:
   ```
   swimCoach/web-client/public/drills/
   ```

4. **Add Test Videos to you local folder**
   From:  
   `FinalDeliverables-MVP-PRS-NUS-ISS-MTech-Part-Time-Jan25-Group-2 > supporting-files > test-videos`

5. **Run the App**
   - Windows: Right-click `run_local.bat` → Run as Administrator  
   - Mac/Linux: Run `run_local.sh` with proper permissions  

6. **Access the App**
   Open [http://localhost:5173/](http://localhost:5173/) in your browser.

7. **Login Credentials**
   ```
   Username: test@example.com
   Password: Test1234
   ```

---

## 🧩 Manual Run Instructions

### 1️⃣ Backend Setup

```bash
cd backend
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python setup_db.py
python main.py
```

> 🔹 Make sure **all Python packages are installed** (Flask, SQLAlchemy, pandas, numpy, OpenCV).

### 2️⃣ Frontend Setup

```bash
cd ../web-client
npm install
npm run dev
```

> 🔹 Ensure the **backend is running on port 5000** before starting frontend.

### 3️⃣ Access the App

Open: [http://localhost:5173/](http://localhost:5173/)

---

## 💬 Feedback / Issues / Suggestions

| Name | Student ID | Email |
|------|------------|-------|
| Ekta Paresh Upadhyay | A0315368Y | [e1509807@u.nus.edu](mailto:e1509807@u.nus.edu) |
| Ramu Gogulanaath | A0315385B | [gogulanaath@u.nus.edu](mailto:gogulanaath@u.nus.edu) |
| Perumal Lingon | A0092649X | [e1512334@u.nus.edu](mailto:e1512334@u.nus.edu) |
| Muhammad Khairulanwar Bin Raduan | A0315581E | [e1512329@u.nus.edu](mailto:e1512329@u.nus.edu) |

---

Copyright © 2025  
MTech-AIS Part-time (Jan 2025) – Group 2, NUS-ISS

---

