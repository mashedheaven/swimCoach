"""
SwimSensei - 2.1 Model Validation, Comparison & Recommendation
--------------------------------------------------------------
Loads trained models (RF, SVM, GB, CNN, TCN),
evaluates them on the same test dataset, and
plots comparative performance (Accuracy, Precision, Recall, F1, Confusion Matrix).

Usage:
  python 2.1_model_validation_comparison.py --dataset pre
  python 2.1_model_validation_comparison.py --dataset post

Outputs:
  results/model_performance_summary_{dataset}.csv
  results/plots/{dataset}/*.png
"""

import os
import pickle
import argparse
import numpy as np
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
from pathlib import Path
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    confusion_matrix, classification_report
)
import tensorflow as tf

# ---------- Configuration ----------
BASE_DIR = Path(r"G:\My Drive\MTech\Course material\Semester 2\SemProject\SwimIQ")
RESULTS_DIR = BASE_DIR / "results"
POSE_DIR = RESULTS_DIR / "pose_keypoints"

# Dataset paths
DATASET_PATHS = {
    "pre": POSE_DIR / "all_pose_keypoints.csv",
    "post": POSE_DIR / "pose_temporal_features.csv"
}


# ---------- Load Data ----------
def load_test_data(dataset_type):
    """Load and prepare test dataset"""
    data_path = DATASET_PATHS[dataset_type]

    if not data_path.exists():
        raise FileNotFoundError(f"Dataset not found: {data_path}")

    print(f"📦 Loading dataset → {data_path.name}")
    df = pd.read_csv(data_path)

    # Identify label column
    label_col = None
    if "stroke_type" in df.columns:
        label_col = "stroke_type"
    elif "stroke_label" in df.columns:
        label_col = "stroke_label"
    else:
        raise ValueError("No stroke label column found!")

    # Identify columns to drop
    if dataset_type == "pre":
        drop_cols = [label_col, "subfolder", "frame"]
    else:
        drop_cols = [label_col, "subfolder", "window_start", "window_end", "window_size"]

    drop_cols = [c for c in drop_cols if c in df.columns]
    X = df.drop(columns=drop_cols)
    y = df[label_col]

    # Load saved label encoder and scaler
    model_dir = RESULTS_DIR / "models" / dataset_type

    with open(model_dir / "label_encoder.pkl", "rb") as f:
        le = pickle.load(f)
    with open(model_dir / "scaler.pkl", "rb") as f:
        scaler = pickle.load(f)

    # Transform
    y_enc = le.transform(y)

    # Split same way as training (to get same test set)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y_enc,
        test_size=0.2,
        stratify=y_enc,
        random_state=42
    )

    # Scale
    X_test_scaled = scaler.transform(X_test)
    X_test_dl = np.expand_dims(X_test_scaled, axis=-1)

    print(f"✅ Test samples: {len(X_test)}")
    print(f"✅ Features: {X_test.shape[1]}")
    print(f"✅ Classes: {le.classes_}")

    return X_test_scaled, X_test_dl, y_test, le


# ---------- Model Loading ----------
def load_model(path):
    """Load model from file"""
    if path.suffix == ".pkl":
        with open(path, "rb") as f:
            return pickle.load(f), "classical"
    elif path.suffix == ".h5":
        return tf.keras.models.load_model(path), "dl"
    return None, None


# ---------- Model Evaluation ----------
def evaluate_model(model, kind, name, X_classical, X_dl, y_test, le, plot_dir):
    """Evaluate a single model and generate confusion matrix"""
    print(f"\n📊 Evaluating {name}...")

    # Get predictions
    if kind == "classical":
        preds = model.predict(X_classical)
    else:
        preds = np.argmax(model.predict(X_dl, verbose=0), axis=1)

    # Calculate metrics
    acc = accuracy_score(y_test, preds)
    prec = precision_score(y_test, preds, average="macro", zero_division=0)
    rec = recall_score(y_test, preds, average="macro", zero_division=0)
    f1 = f1_score(y_test, preds, average="macro", zero_division=0)

    print(f"   Accuracy: {acc:.3f}")
    print(f"   Precision: {prec:.3f}")
    print(f"   Recall: {rec:.3f}")
    print(f"   F1: {f1:.3f}")

    # Classification report
    print(f"\n{classification_report(y_test, preds, target_names=le.classes_, zero_division=0)}")

    # Confusion matrix
    cm = confusion_matrix(y_test, preds)
    plt.figure(figsize=(8, 6))
    sns.heatmap(
        cm, annot=True, fmt="d", cmap="Blues",
        xticklabels=le.classes_, yticklabels=le.classes_,
        cbar_kws={'label': 'Count'}
    )
    plt.title(f"{name} - Confusion Matrix", fontsize=14, fontweight='bold')
    plt.xlabel("Predicted", fontsize=12)
    plt.ylabel("True", fontsize=12)
    plt.tight_layout()
    plt.savefig(plot_dir / f"{name}_confusion_matrix.png", dpi=300)
    plt.close()

    return {
        "Model": name,
        "Accuracy": acc,
        "Precision": prec,
        "Recall": rec,
        "F1": f1
    }


# ---------- Main Validation Pipeline ----------
def main():
    parser = argparse.ArgumentParser(description="Validate and compare all models")
    parser.add_argument(
        "--dataset",
        type=str,
        choices=["pre", "post"],
        required=True,
        help="Dataset type: 'pre' or 'post'"
    )
    args = parser.parse_args()

    print("=" * 70)
    print("🏊 SwimSensei - Model Validation & Comparison")
    print("=" * 70)
    print(f"Dataset: {args.dataset}-temporal")
    print("=" * 70)

    # Setup directories
    model_dir = RESULTS_DIR / "models" / args.dataset
    plot_dir = RESULTS_DIR / "plots" / args.dataset
    plot_dir.mkdir(parents=True, exist_ok=True)

    # Load test data
    X_test_scaled, X_test_dl, y_test, le = load_test_data(args.dataset)

    # Evaluate all models
    results = []
    print("\n" + "=" * 70)
    print("🔍 Evaluating All Models")
    print("=" * 70)

    for model_file in sorted(model_dir.glob("*.pkl")) + sorted(model_dir.glob("*.h5")):
        if model_file.name in ["scaler.pkl", "label_encoder.pkl"]:
            continue

        model, kind = load_model(model_file)
        if model is None:
            continue

        name = model_file.stem.replace("_model", "")
        metrics = evaluate_model(
            model, kind, name,
            X_test_scaled, X_test_dl,
            y_test, le, plot_dir
        )
        results.append(metrics)

    # Save summary
    df_summary = pd.DataFrame(results).sort_values("F1", ascending=False)
    summary_path = RESULTS_DIR / f"model_performance_summary_{args.dataset}.csv"
    df_summary.to_csv(summary_path, index=False)

    print("\n" + "=" * 70)
    print("📊 Performance Summary")
    print("=" * 70)
    print(df_summary.to_string(index=False))
    print(f"\n💾 Summary saved to: {summary_path}")

    # Plot metric comparison
    plt.figure(figsize=(12, 6))
    df_melted = df_summary.melt(
        id_vars="Model",
        value_vars=["Accuracy", "Precision", "Recall", "F1"],
        var_name="Metric",
        value_name="Score"
    )
    sns.barplot(
        data=df_melted,
        x="Model",
        y="Score",
        hue="Metric",
        palette="viridis"
    )
    plt.ylim(0, 1)
    plt.title(f"Model Performance Comparison ({args.dataset}-temporal)", fontsize=14, fontweight='bold')
    plt.xlabel("Model", fontsize=12)
    plt.ylabel("Score", fontsize=12)
    plt.legend(loc="lower right", fontsize=10)
    plt.xticks(rotation=15)
    plt.tight_layout()
    plt.savefig(plot_dir / "model_metric_comparison.png", dpi=300)
    plt.close()
    print(f"📊 Comparison plot saved to: {plot_dir / 'model_metric_comparison.png'}")

    # Recommendation
    best_model = df_summary.iloc[0]
    print("\n" + "=" * 70)
    print("🏆 Recommended Model")
    print("=" * 70)
    print(f"Model: {best_model['Model']}")
    print(f"Accuracy: {best_model['Accuracy']:.3f}")
    print(f"Precision: {best_model['Precision']:.3f}")
    print(f"Recall: {best_model['Recall']:.3f}")
    print(f"Macro-F1: {best_model['F1']:.3f}")
    print("=" * 70)


if __name__ == "__main__":
    main()