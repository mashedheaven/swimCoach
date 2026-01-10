"""
SwimSensei - Model Training Script
Adapted from teammate's 2.0_train_all_models.py
Trains models using temporal aggregated features
"""

import os
import pickle
import argparse
import numpy as np
import pandas as pd
from pathlib import Path
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.svm import SVC
from sklearn.metrics import accuracy_score, classification_report
import tensorflow as tf
from tensorflow.keras import layers, models, callbacks
from datetime import datetime

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data" / "processed"
MODELS_DIR = PROJECT_ROOT / "models" / "trained"
LOGS_DIR = PROJECT_ROOT / "logs"

# Create directories
MODELS_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

# Reproducibility
np.random.seed(42)
tf.random.set_seed(42)
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"


def load_temporal_dataset(csv_path: str):
    """
    Load temporal aggregated features dataset
    
    Args:
        csv_path: Path to pose_temporal_features.csv
        
    Returns:
        X, y, label_encoder, dataset_info
    """
    print(f"📦 Loading dataset → {csv_path}")
    df = pd.read_csv(csv_path)
    
    # Identify label column
    label_col = "stroke_type" if "stroke_type" in df.columns else "stroke_label"
    
    # Drop metadata columns
    meta_cols = [label_col, "video_id", "window_index"]
    meta_cols = [c for c in meta_cols if c in df.columns]
    
    X = df.drop(columns=meta_cols)
    y = df[label_col]
    
    # Encode labels
    le = LabelEncoder()
    y_enc = le.fit_transform(y)
    
    dataset_info = {
        "samples": len(df),
        "features": X.shape[1],
        "classes": list(le.classes_),
        "num_classes": len(le.classes_)
    }
    
    print(f"✅ Dataset loaded")
    print(f"   Samples: {dataset_info['samples']}")
    print(f"   Features: {dataset_info['features']}")
    print(f"   Classes: {dataset_info['classes']}")
    
    return X, y_enc, le, dataset_info


def train_random_forest(X_train, y_train, X_test, y_test, le):
    """Train Random Forest"""
    print("\n🌲 Training Random Forest...")
    
    rf = RandomForestClassifier(
        n_estimators=200,
        max_depth=20,
        min_samples_split=5,
        random_state=42,
        n_jobs=-1
    )
    rf.fit(X_train, y_train)
    
    preds = rf.predict(X_test)
    acc = accuracy_score(y_test, preds)
    
    print(f"   Accuracy: {acc:.3f}")
    
    return rf, acc


def train_svm(X_train, y_train, X_test, y_test, le):
    """Train SVM"""
    print("\n🎯 Training SVM...")
    
    svm = SVC(
        kernel="rbf",
        C=5,
        gamma="scale",
        probability=True,
        random_state=42
    )
    svm.fit(X_train, y_train)
    
    preds = svm.predict(X_test)
    acc = accuracy_score(y_test, preds)
    
    print(f"   Accuracy: {acc:.3f}")
    
    return svm, acc


def build_cnn(input_shape, num_classes):
    """Build CNN model"""
    inputs = layers.Input(shape=input_shape)
    x = layers.Conv1D(64, 5, activation="relu", padding="same")(inputs)
    x = layers.BatchNormalization()(x)
    
    for filters in [64, 128, 128]:
        shortcut = x
        x = layers.Conv1D(filters, 3, activation="relu", padding="same")(x)
        x = layers.BatchNormalization()(x)
        x = layers.Conv1D(filters, 3, padding="same")(x)
        x = layers.BatchNormalization()(x)
        
        if shortcut.shape[-1] != filters:
            shortcut = layers.Conv1D(filters, 1, padding="same")(shortcut)
        
        x = layers.add([x, shortcut])
        x = layers.Activation("relu")(x)
    
    x = layers.GlobalAveragePooling1D()(x)
    x = layers.Dropout(0.3)(x)
    x = layers.Dense(128, activation="relu")(x)
    x = layers.Dropout(0.2)(x)
    outputs = layers.Dense(num_classes, activation="softmax")(x)
    
    model = models.Model(inputs, outputs)
    model.compile(
        optimizer="adam",
        loss="sparse_categorical_crossentropy",
        metrics=["accuracy"]
    )
    return model


def train_cnn(X_train, y_train, X_test, y_test, num_classes):
    """Train CNN"""
    print("\n🧠 Training CNN...")
    
    X_train_dl = np.expand_dims(X_train, axis=-1)
    X_test_dl = np.expand_dims(X_test, axis=-1)
    
    model = build_cnn((X_train_dl.shape[1], 1), num_classes)
    
    early_stop = callbacks.EarlyStopping(
        patience=10,
        restore_best_weights=True,
        monitor="val_accuracy"
    )
    
    model.fit(
        X_train_dl, y_train,
        validation_split=0.2,
        epochs=50,
        batch_size=16,
        verbose=0,
        callbacks=[early_stop]
    )
    
    loss, acc = model.evaluate(X_test_dl, y_test, verbose=0)
    print(f"   Accuracy: {acc:.3f}")
    
    return model, acc


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=str, required=True, help="Path to temporal features CSV")
    args = parser.parse_args()
    
    print("=" * 70)
    print("🏊 SwimSensei - Model Training")
    print("=" * 70)
    
    # Load data
    X, y_enc, le, info = load_temporal_dataset(args.dataset)
    
    # Split data
    X_train, X_test, y_train, y_test = train_test_split(
        X, y_enc,
        test_size=0.2,
        stratify=y_enc,
        random_state=42
    )
    
    # Scale features
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)
    
    print(f"\n✅ Train samples: {len(X_train)}")
    print(f"✅ Test samples: {len(X_test)}")
    
    # Train models
    results = []
    
    rf_model, rf_acc = train_random_forest(X_train_scaled, y_train, X_test_scaled, y_test, le)
    results.append({"Model": "RandomForest", "Accuracy": rf_acc})
    
    svm_model, svm_acc = train_svm(X_train_scaled, y_train, X_test_scaled, y_test, le)
    results.append({"Model": "SVM", "Accuracy": svm_acc})
    
    cnn_model, cnn_acc = train_cnn(X_train_scaled, y_train, X_test_scaled, y_test, info['num_classes'])
    results.append({"Model": "CNN", "Accuracy": cnn_acc})
    
    # Save models
    print("\n💾 Saving models...")
    with open(MODELS_DIR / "rf_model.pkl", "wb") as f:
        pickle.dump(rf_model, f)
    with open(MODELS_DIR / "svm_model.pkl", "wb") as f:
        pickle.dump(svm_model, f)
    with open(MODELS_DIR / "scaler.pkl", "wb") as f:
        pickle.dump(scaler, f)
    with open(MODELS_DIR / "label_encoder.pkl", "wb") as f:
        pickle.dump(le, f)
    
    cnn_model.save(MODELS_DIR / "cnn_model_legacy.h5", save_format='h5')
    
    # Save summary
    summary_df = pd.DataFrame(results)
    summary_df.to_csv(LOGS_DIR / "training_summary.csv", index=False)
    
    print("\n=" * 70)
    print("✅ Training Complete!")
    print("=" * 70)
    print(summary_df.to_string(index=False))
    print(f"\n💾 Models saved to: {MODELS_DIR}")
    print("=" * 70)


if __name__ == "__main__":
    main()
