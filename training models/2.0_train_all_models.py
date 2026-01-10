"""
SwimSensei - 2.0 Train All Models (Model Generation Phase)
-----------------------------------------------------------
Generates and saves all SwimSensei models using either:
  A) all_pose_keypoints.csv (pre-temporal: 203 frames, 132 features)
  B) pose_temporal_features.csv (post-temporal: ~40 windows, 660 features)

Models:
  1. Random Forest (Classical)
  2. Support Vector Machine (Classical)
  3. Gradient Boosting (Classical)
  4. CNN (ResNet-style)
  5. TCN (3-layer dilated)

Usage:
  python 2.0_train_all_models.py --dataset pre    # Use all_pose_keypoints.csv
  python 2.0_train_all_models.py --dataset post   # Use pose_temporal_features.csv

Output:
  /results/models/{dataset_type}/*.pkl or *.h5
  /results/logs/training_summary_{dataset_type}.csv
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

# ---------- Configuration ----------
BASE_DIR = Path(r"G:\My Drive\MTech\Course material\Semester 2\SemProject\SwimIQ")
RESULTS_DIR = BASE_DIR / "results"
POSE_DIR = RESULTS_DIR / "pose_keypoints"

# Dataset paths
DATASET_PATHS = {
    "pre": POSE_DIR / "all_pose_keypoints.csv",  # Pre-temporal
    "post": POSE_DIR / "pose_temporal_features.csv"  # Post-temporal
}

# Reproducibility
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"
np.random.seed(42)
tf.random.set_seed(42)


# ---------- Data Loading ----------
def load_dataset(dataset_type):
    """
    Load and prepare dataset based on type.

    Args:
        dataset_type: 'pre' or 'post'

    Returns:
        X, y, label_encoder, dataset_info
    """
    data_path = DATASET_PATHS[dataset_type]

    if not data_path.exists():
        raise FileNotFoundError(f"Dataset not found: {data_path}")

    print(f"📦 Loading dataset → {data_path.name}")
    df = pd.read_csv(data_path)

    # Identify label column (handle both stroke_type and stroke_label)
    label_col = None
    if "stroke_type" in df.columns:
        label_col = "stroke_type"
    elif "stroke_label" in df.columns:
        label_col = "stroke_label"
    else:
        raise ValueError("No stroke label column found! Expected 'stroke_type' or 'stroke_label'")

    print(f"[ℹ️] Using label column: {label_col}")

    # Identify columns to drop
    if dataset_type == "pre":
        # Pre-temporal: drop metadata columns
        drop_cols = [label_col, "subfolder", "frame"]
    else:
        # Post-temporal: drop metadata columns
        drop_cols = [label_col, "subfolder", "window_start", "window_end", "window_size"]

    # Drop columns that exist
    drop_cols = [c for c in drop_cols if c in df.columns]
    X = df.drop(columns=drop_cols)
    y = df[label_col]

    # Encode labels
    le = LabelEncoder()
    y_enc = le.fit_transform(y)

    dataset_info = {
        "type": dataset_type,
        "samples": len(df),
        "features": X.shape[1],
        "classes": list(le.classes_),
        "num_classes": len(le.classes_),
        "label_column": label_col
    }

    print(f"✅ Dataset loaded successfully")
    print(f"   Type: {dataset_type}-temporal")
    print(f"   Samples: {dataset_info['samples']}")
    print(f"   Features: {dataset_info['features']}")
    print(f"   Classes: {dataset_info['classes']}")
    print(f"   Distribution:\n{y.value_counts()}")

    return X, y_enc, le, dataset_info


# ---------- Utility Functions ----------
def save_pickle(model, name, output_dir):
    """Save scikit-learn model as pickle"""
    filepath = output_dir / f"{name}.pkl"
    with open(filepath, "wb") as f:
        pickle.dump(model, f)
    print(f"[💾] Saved {name}.pkl")


def save_h5(model, name, output_dir):
    """Save Keras model as H5"""
    filepath = output_dir / f"{name}.h5"
    model.save(filepath)
    print(f"[💾] Saved {name}.h5")


def evaluate_and_log(name, model, X_test, y_test, le):
    """Evaluate model and return metrics"""
    preds = model.predict(X_test)
    acc = accuracy_score(y_test, preds)

    print(f"\n📊 {name} Results:")
    print(f"   Accuracy: {acc:.3f}")
    print(f"\n{classification_report(y_test, preds, target_names=le.classes_)}")

    return {
        "Model": name,
        "Accuracy": acc,
        "Timestamp": datetime.now()
    }


# ---------- Classical Models ----------
def train_random_forest(X_train, y_train, X_test, y_test, le, output_dir):
    """Train Random Forest classifier"""
    print("\n" + "=" * 60)
    print("🌲 Training Random Forest...")
    print("=" * 60)

    rf = RandomForestClassifier(
        n_estimators=200,
        max_depth=20,
        min_samples_split=5,
        random_state=42,
        n_jobs=-1
    )
    rf.fit(X_train, y_train)

    metrics = evaluate_and_log("RandomForest", rf, X_test, y_test, le)
    save_pickle(rf, "RF_model", output_dir)

    return metrics


def train_svm(X_train, y_train, X_test, y_test, le, output_dir):
    """Train Support Vector Machine"""
    print("\n" + "=" * 60)
    print("🎯 Training Support Vector Machine...")
    print("=" * 60)

    svm = SVC(
        kernel="rbf",
        C=5,
        gamma="scale",
        probability=True,
        random_state=42
    )
    svm.fit(X_train, y_train)

    metrics = evaluate_and_log("SVM", svm, X_test, y_test, le)
    save_pickle(svm, "SVM_model", output_dir)

    return metrics


def train_gradient_boosting(X_train, y_train, X_test, y_test, le, output_dir):
    """Train Gradient Boosting classifier"""
    print("\n" + "=" * 60)
    print("📈 Training Gradient Boosting...")
    print("=" * 60)

    gb = GradientBoostingClassifier(
        n_estimators=300,
        learning_rate=0.05,
        max_depth=5,
        random_state=42
    )
    gb.fit(X_train, y_train)

    metrics = evaluate_and_log("GradientBoosting", gb, X_test, y_test, le)
    save_pickle(gb, "GB_model", output_dir)

    return metrics


# ---------- Deep Learning Models ----------
def build_cnn(input_shape, num_classes):
    """Build CNN with ResNet-style residual connections"""
    inputs = layers.Input(shape=input_shape)
    x = layers.Conv1D(64, 5, activation="relu", padding="same")(inputs)
    x = layers.BatchNormalization()(x)

    for filters in [64, 128, 128]:
        shortcut = x
        x = layers.Conv1D(filters, 3, activation="relu", padding="same")(x)
        x = layers.BatchNormalization()(x)
        x = layers.Conv1D(filters, 3, padding="same")(x)
        x = layers.BatchNormalization()(x)

        # Match dimensions if needed (for residual connection)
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


def train_cnn(X_train, y_train, X_test, y_test, num_classes, le, output_dir):
    """Train CNN model"""
    print("\n" + "=" * 60)
    print("🧠 Training CNN (ResNet-style)...")
    print("=" * 60)

    # Prepare data for deep learning (add channel dimension)
    X_train_dl = np.expand_dims(X_train, axis=-1)
    X_test_dl = np.expand_dims(X_test, axis=-1)

    # Build model
    model = build_cnn((X_train_dl.shape[1], 1), num_classes)

    # Callbacks
    early_stop = callbacks.EarlyStopping(
        patience=10,
        restore_best_weights=True,
        monitor="val_accuracy"
    )
    checkpoint = callbacks.ModelCheckpoint(
        filepath=str(output_dir / "CNN_model.h5"),
        monitor="val_accuracy",
        save_best_only=True,
        verbose=0
    )

    # Train
    history = model.fit(
        X_train_dl, y_train,
        validation_split=0.2,
        epochs=50,
        batch_size=16,
        verbose=1,
        callbacks=[early_stop, checkpoint]
    )

    # Evaluate
    loss, acc = model.evaluate(X_test_dl, y_test, verbose=0)
    preds = np.argmax(model.predict(X_test_dl, verbose=0), axis=1)

    print(f"\n📊 CNN Results:")
    print(f"   Accuracy: {acc:.3f}")
    print(f"\n{classification_report(y_test, preds, target_names=le.classes_)}")

    return {
        "Model": "CNN",
        "Accuracy": acc,
        "Timestamp": datetime.now()
    }


def build_tcn(input_shape, num_classes):
    """Build Temporal Convolutional Network"""
    inputs = layers.Input(shape=input_shape)
    x = inputs

    for d in [1, 2, 4]:
        x = layers.Conv1D(128, 3, dilation_rate=d, padding="causal", activation="relu")(x)
        x = layers.BatchNormalization()(x)
        x = layers.Dropout(0.3)(x)

    x = layers.GlobalAveragePooling1D()(x)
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


def train_tcn(X_train, y_train, X_test, y_test, num_classes, le, output_dir):
    """Train TCN model"""
    print("\n" + "=" * 60)
    print("⏱️ Training TCN (Temporal Convolutional Network)...")
    print("=" * 60)

    # Prepare data
    X_train_dl = np.expand_dims(X_train, axis=-1)
    X_test_dl = np.expand_dims(X_test, axis=-1)

    # Build model
    model = build_tcn((X_train_dl.shape[1], 1), num_classes)

    # Callbacks
    early_stop = callbacks.EarlyStopping(
        patience=10,
        restore_best_weights=True,
        monitor="val_accuracy"
    )
    checkpoint = callbacks.ModelCheckpoint(
        filepath=str(output_dir / "TCN_model.h5"),
        monitor="val_accuracy",
        save_best_only=True,
        verbose=0
    )

    # Train
    history = model.fit(
        X_train_dl, y_train,
        validation_split=0.2,
        epochs=50,
        batch_size=16,
        verbose=1,
        callbacks=[early_stop, checkpoint]
    )

    # Evaluate
    loss, acc = model.evaluate(X_test_dl, y_test, verbose=0)
    preds = np.argmax(model.predict(X_test_dl, verbose=0), axis=1)

    print(f"\n📊 TCN Results:")
    print(f"   Accuracy: {acc:.3f}")
    print(f"\n{classification_report(y_test, preds, target_names=le.classes_)}")

    return {
        "Model": "TCN",
        "Accuracy": acc,
        "Timestamp": datetime.now()
    }


# ---------- Main Training Pipeline ----------
def main():
    parser = argparse.ArgumentParser(description="Train all SwimSensei models")
    parser.add_argument(
        "--dataset",
        type=str,
        choices=["pre", "post"],
        required=True,
        help="Dataset type: 'pre' (all_pose_keypoints.csv) or 'post' (pose_temporal_features.csv)"
    )
    args = parser.parse_args()

    print("=" * 70)
    print("🏊 SwimSensei - Model Training Pipeline")
    print("=" * 70)
    print(f"Dataset: {args.dataset}-temporal")
    print("=" * 70)

    # Load dataset
    X, y_enc, le, dataset_info = load_dataset(args.dataset)

    # Create output directories
    model_dir = RESULTS_DIR / "models" / args.dataset
    log_dir = RESULTS_DIR / "logs"
    model_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)

    # Split data
    print(f"\n📊 Splitting data (80/20 train/test split)...")
    X_train, X_test, y_train, y_test = train_test_split(
        X, y_enc,
        test_size=0.2,
        stratify=y_enc,
        random_state=42
    )

    # Scale features
    print(f"🔧 Scaling features...")
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    # Save scaler
    with open(model_dir / "scaler.pkl", "wb") as f:
        pickle.dump(scaler, f)
    with open(model_dir / "label_encoder.pkl", "wb") as f:
        pickle.dump(le, f)

    print(f"✅ Train samples: {len(X_train)}")
    print(f"✅ Test samples: {len(X_test)}")

    # Train all models
    summary = []

    # Classical models
    summary.append(train_random_forest(X_train_scaled, y_train, X_test_scaled, y_test, le, model_dir))
    summary.append(train_svm(X_train_scaled, y_train, X_test_scaled, y_test, le, model_dir))
    summary.append(train_gradient_boosting(X_train_scaled, y_train, X_test_scaled, y_test, le, model_dir))

    # Deep learning models
    summary.append(
        train_cnn(X_train_scaled, y_train, X_test_scaled, y_test, dataset_info['num_classes'], le, model_dir))
    summary.append(
        train_tcn(X_train_scaled, y_train, X_test_scaled, y_test, dataset_info['num_classes'], le, model_dir))

    # Save summary
    summary_df = pd.DataFrame(summary)
    summary_path = log_dir / f"training_summary_{args.dataset}.csv"
    summary_df.to_csv(summary_path, index=False)

    print("\n" + "=" * 70)
    print("✅ Model Training Completed!")
    print("=" * 70)
    print(f"\n📋 Training Summary:")
    print(summary_df.to_string(index=False))
    print(f"\n💾 Models saved to: {model_dir}")
    print(f"📊 Summary saved to: {summary_path}")
    print("=" * 70)


if __name__ == "__main__":
    main()