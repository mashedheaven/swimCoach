import pickle
import numpy as np
from tensorflow.keras.models import load_model
from pathlib import Path

MODEL_DIR = Path("pretrained-models")

# Load Random Forest for example
with open(MODEL_DIR / "RF_model.pkl", "rb") as f:
    rf_model = pickle.load(f)

# Load CNN model
cnn_model = load_model(MODEL_DIR / "CNN_model.h5")

# Load scaler and label encoder
with open(MODEL_DIR / "scaler.pkl", "rb") as f:
    scaler = pickle.load(f)
with open(MODEL_DIR / "label_encoder.pkl", "rb") as f:
    label_encoder = pickle.load(f)

# Load example feature vector (replace with real path)
import pandas as pd
feature_csv_path = Path(__file__).resolve().parent.parent / "data" / "processed" / "dataset" / "test_feature_vector.csv"
feature_df = pd.read_csv(feature_csv_path)
feature_vector = feature_df.iloc[0].values

# Scale input for classical models
X_scaled = scaler.transform([feature_vector])

# Predict using RF model
rf_pred_idx = rf_model.predict(X_scaled)[0]
rf_label = label_encoder.inverse_transform([rf_pred_idx])[0]

print("Random Forest predicted label:", rf_label)

# Predict using CNN
cnn_input = np.expand_dims(np.expand_dims(feature_vector, axis=0), axis=-1)
cnn_pred_idx = np.argmax(cnn_model.predict(cnn_input), axis=1)[0]
cnn_label = label_encoder.inverse_transform([cnn_pred_idx])[0]

print("CNN predicted label:", cnn_label)
