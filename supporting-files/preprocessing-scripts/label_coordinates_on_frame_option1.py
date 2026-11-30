import cv2
import mediapipe as mp
from pathlib import Path

mp_drawing = mp.solutions.drawing_utils
mp_pose = mp.solutions.pose

# Load one image/frame
image_path = Path("../data/processed/frames/breaststroke_008/frame_1760184277207_2371.jpg")
output_dir = Path("../data/processed/frames_labeled1")
output_dir.mkdir(parents=True, exist_ok=True)

# ✅ Read image with OpenCV
image = cv2.imread(str(image_path))

pose = mp_pose.Pose(static_image_mode=True)
results = pose.process(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))

if results.pose_landmarks:
    height, width, _ = image.shape

    # ✅ Draw the skeleton
    mp_drawing.draw_landmarks(
        image, results.pose_landmarks, mp_pose.POSE_CONNECTIONS,
        mp_drawing.DrawingSpec(color=(0, 255, 0), thickness=2, circle_radius=2),
        mp_drawing.DrawingSpec(color=(255, 0, 0), thickness=2)
    )

    # ✅ Draw index numbers for each keypoint
    for idx, lm in enumerate(results.pose_landmarks.landmark):
        x, y = int(lm.x * width), int(lm.y * height)
        cv2.putText(image, str(idx), (x, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1)

# ✅ Save the labeled image
out_path = output_dir / "test3_labeled.jpg"
cv2.imwrite(str(out_path), image)
print(f"✅ Labeled image saved at: {out_path}")

# ✅ Display the result
cv2.imshow("Pose Keypoints with Indices", image)
cv2.waitKey(0)
cv2.destroyAllWindows()

pose.close()
