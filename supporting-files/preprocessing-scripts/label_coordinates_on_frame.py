import cv2
import mediapipe as mp
from pathlib import Path

# Input frame and output folder
frame_path = Path("../data/processed/frames/breaststroke_008/frame_1760183889962_194.jpg")
output_dir = Path("../data/processed/frames_labeled")
output_dir.mkdir(parents=True, exist_ok=True)

mp_pose = mp.solutions.pose
pose = mp_pose.Pose(static_image_mode=True)

# Generate list of landmark names (PoseLandmark enum)
landmark_names = [lm.name for lm in mp_pose.PoseLandmark]

# Load image
image = cv2.imread(str(frame_path))
results = pose.process(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))

if results.pose_landmarks:
    h, w, _ = image.shape

    # Draw name and index for each landmark
    for idx, lm in enumerate(results.pose_landmarks.landmark):
        x, y = int(lm.x * w), int(lm.y * h)
        name = landmark_names[idx].replace("LEFT_", "L_").replace("RIGHT_", "R_")
        cv2.circle(image, (x, y), 3, (0, 255, 0), -1)
        cv2.putText(image, f"{idx}:{name}", (x, y - 4),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 255, 255), 1)

# Save the labeled image
out_path = output_dir / f"{frame_path.stem}_labeled.jpg"
cv2.imwrite(str(out_path), image)
print(f"✅ Labeled image saved to: {out_path}")

pose.close()
