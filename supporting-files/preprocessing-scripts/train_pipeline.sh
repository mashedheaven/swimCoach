#!/bin/bash

# SwimSensei Training Pipeline
# Run complete pipeline from videos to trained models

echo "🏊 SwimSensei Training Pipeline"
echo "================================"

# Step 1: Extract frames (if needed)
# python preprocessing/frame_extractor.py --video_path data/raw/videos/ --output_dir data/processed/frames/

# Step 2: Extract poses
# python sensing/pose_extractor.py --input_root data/processed/frames/ --output_root data/processed/keypoints/

# Step 3: Aggregate temporal features
python ../models/temporal_aggregator.py \
  --input_csv ../data/processed/keypoints/all_pose_keypoints.csv \
  --output_csv ../data/processed/dataset/pose_temporal_features.csv

# Step 4: Train models
python ../models/train_models.py \
  --dataset ../data/processed/dataset/pose_temporal_features.csv

echo "✅ Training pipeline complete!"
