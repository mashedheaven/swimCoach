import pickle
import numpy as np
from tensorflow.keras.models import load_model
from pathlib import Path
import tensorflow as tf

# Path to models and scaler/encoder folder
MODEL_DIR = Path(__file__).resolve().parent / "pretrained-models"

# Load classical ML models
with open(MODEL_DIR / "RF_model.pkl", "rb") as f:
    rf_model = pickle.load(f)

with open(MODEL_DIR / "SVM_model.pkl", "rb") as f:
    svm_model = pickle.load(f)

# Load scaler and label encoder
with open(MODEL_DIR / "scaler.pkl", "rb") as f:
    scaler = pickle.load(f)

with open(MODEL_DIR / "label_encoder.pkl", "rb") as f:
    label_encoder = pickle.load(f)

# Load deep learning models
cnn_model = load_model(MODEL_DIR / "CNN_model.h5")
tcn_model = load_model(MODEL_DIR / "TCN_model.h5")

# Load feature vector CSV produced by extract_feature_vector.py
import pandas as pd
feature_csv_path = Path(__file__).resolve().parent.parent / "data" / "processed" / "dataset" / "test_feature_vector.csv"

feature_df = pd.read_csv(feature_csv_path)
feature_vector = feature_df.iloc[0].values  # Use first window features

# Scale feature vector
X_scaled = scaler.transform([feature_vector])

# Classical model predictions
rf_pred_idx = rf_model.predict(X_scaled)[0]
svm_pred_idx = svm_model.predict(X_scaled)[0]

# Deep learning model inputs
cnn_input = np.expand_dims(np.expand_dims(feature_vector, axis=0), axis=-1)  # Shape: (1, features, 1)
tcn_input = np.expand_dims(np.expand_dims(feature_vector, axis=0), axis=-1)

cnn_pred_idx = np.argmax(cnn_model.predict(cnn_input), axis=1)[0]
tcn_pred_idx = np.argmax(tcn_model.predict(tcn_input), axis=1)[0]

# Decode predicted labels
rf_label = label_encoder.inverse_transform([rf_pred_idx])[0]
svm_label = label_encoder.inverse_transform([svm_pred_idx])[0]
cnn_label = label_encoder.inverse_transform([cnn_pred_idx])[0]
tcn_label = label_encoder.inverse_transform([tcn_pred_idx])[0]

# Show predictions
print("Random Forest Prediction:", rf_label)
print("SVM Prediction:", svm_label)
print("CNN Prediction:", cnn_label)
print("TCN Prediction:", tcn_label)
