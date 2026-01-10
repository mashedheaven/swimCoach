"""
1.5.3_mlmodel_label_frame_quality_assessment.py
SwimSensei – Phase 3: ML training on labeled frame quality (group-aware + 5-fold CV)
------------------------------------------------------------------------------------

Features:
  - Loads labeled frames from:
        <labeled_data_folder>/{correct,wrong[,marginal]}
  - Extracts features (basic + swim-specific)
  - Group-aware splitting:
        * Holdout split with GroupShuffleSplit (by video/clip)
        * 5-fold GroupKFold cross-validation (no leakage across groups)
  - Trains multiple models (RF/GB/LinearSVM/XGBoost if available)
  - Saves:
        /<model_name>/{model.pkl, metrics.json, confusion_matrix.png, roc_curve.png, feature_importance.png?}
        model_comparison.csv
        cv_results_<model_name>.csv
        cv_summary.csv  (all models, mean±std per metric)

Author: SwimIQ
"""

from __future__ import annotations
import os
import re
import json
import pickle
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple, Dict, Optional

import numpy as np
import pandas as pd
import cv2
import matplotlib.pyplot as plt
from tqdm import tqdm
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    roc_auc_score, roc_curve, confusion_matrix, classification_report
)
from sklearn.model_selection import GroupShuffleSplit, GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.svm import SVC

# Optional XGBoost
try:
    from xgboost import XGBClassifier
    HAVE_XGB = True
except Exception:
    HAVE_XGB = False

plt.switch_backend("Agg")  # headless plotting


# --------------------------------------------------------------------------------------
# Utility: robust group-id extraction to avoid train/test leakage
# --------------------------------------------------------------------------------------
def guess_group_id(img_path: Path, strategy: str = "auto") -> str:
    """
    Heuristically derive a 'video/clip' group id from a filename/path.
    This is CRUCIAL to avoid leakage: frames from same clip must not span train & test.

    Strategies:
      - auto: try filename stem prefix before first '-' or '_' or 'frame'
      - parent2: use the parent folder name just above 'correct/wrong' if present
    """
    name = img_path.stem

    # 1) Try to split on common separators: videoID_frame_XXXX, videoID-XXXX, videoID_XXXX, etc.
    m = re.split(r"[-_]", name)[0]
    if m and not m.isdigit():
        return m.lower()

    # 2) Strip trailing digits (e.g., ClipA00123 -> ClipA)
    m2 = re.sub(r"\d+$", "", name)
    if m2:
        return m2.lower()

    # 3) Use immediate parent if it looks like a clip folder (not 'correct'/'wrong')
    p = img_path.parent.name.lower()
    if p not in {"correct", "wrong", "marginal"}:
        return p

    # 4) Fallback to grandparent (stroke folder)
    return img_path.parent.parent.name.lower()


# --------------------------------------------------------------------------------------
# Feature extraction (keep consistent with Phase-1/2)
# --------------------------------------------------------------------------------------
def _calc_basic_features(img_bgr: np.ndarray) -> Dict[str, float]:
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    blur = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness = float(np.mean(gray))
    contrast = float(np.std(gray))
    edges = cv2.Canny(gray, 100, 200)
    edge_density = float(np.count_nonzero(edges) / edges.size)
    return {
        "blur": blur,
        "brightness": brightness,
        "contrast": contrast,
        "edge_density": edge_density,
    }

def _calc_swim_specific(img_bgr: np.ndarray) -> Dict[str, float]:
    b, g, r = cv2.split(img_bgr)
    denom = np.maximum(r.astype(np.float32) + g.astype(np.float32) + b.astype(np.float32), 1.0)
    blue_dominance = float(np.mean(b.astype(np.float32) / denom))  # turbidity proxy

    # Reflection: % pixels near saturation in any channel
    sat_mask = (b > 245) | (g > 245) | (r > 245)
    reflection_pct = float(np.mean(sat_mask))

    # Motion blur proxy: vertical Sobel energy ratio as a simple signal (no optical flow needed)
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    sobx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    soby = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    gx = float(np.mean(np.abs(sobx)) + 1e-6)
    gy = float(np.mean(np.abs(soby)) + 1e-6)
    motion_blur_ratio = float(min(gx, gy) / max(gx, gy))

    # Lane lines (very rough): count Hough lines after Canny
    edges = cv2.Canny(gray, 100, 200)
    lines = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=80, minLineLength=60, maxLineGap=10)
    num_lane_lines = float(0 if lines is None else len(lines))

    return {
        "blue_dominance": blue_dominance,
        "reflection_pct": reflection_pct,
        "motion_blur_ratio": motion_blur_ratio,
        "num_lane_lines": num_lane_lines,
    }

def extract_features(img_path: Path, feature_set: str = "comprehensive") -> Dict[str, float]:
    img = cv2.imread(str(img_path))
    if img is None:
        return {}
    feats = _calc_basic_features(img)
    if feature_set in ("comprehensive", "advanced"):
        feats.update(_calc_swim_specific(img))
    return feats


# --------------------------------------------------------------------------------------
# Data loading
# --------------------------------------------------------------------------------------
@dataclass
class LabeledSample:
    path: Path
    label: int      # 1 = correct, 0 = wrong, (2 = marginal optional)
    group: str      # inferred group id for leakage-safe splitting

LABEL_MAP_DEFAULT = {"wrong": 0, "correct": 1}  # extend if needed

def load_labeled_dataset(labeled_data_folder: str,
                         include_marginal: bool = False,
                         feature_set: str = "comprehensive"
                         ) -> Tuple[pd.DataFrame, List[str]]:
    """
    Returns:
        df with columns: ['path','label','group', <features...>]
        feature_names: list of feature columns
    """
    root = Path(labeled_data_folder)
    classes = ["wrong", "correct"] + (["marginal"] if include_marginal else [])
    label_map = {**LABEL_MAP_DEFAULT, "marginal": 2}

    samples: List[LabeledSample] = []
    print("=" * 70)
    print("LOADING LABELED DATASET")
    print("=" * 70)

    for cls in classes:
        folder = root / cls
        if not folder.exists():
            print(f"[!] Skipping missing class folder: {folder}")
            continue
        img_paths = [p for p in folder.rglob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".bmp")]
        print(f"Class '{cls}' (label={label_map[cls]}): {len(img_paths)} images")
        for p in img_paths:
            samples.append(LabeledSample(
                path=p,
                label=label_map[cls],
                group=guess_group_id(p, "auto")
            ))

    # Feature extraction
    rows = []
    for s in tqdm(samples, desc="Extracting features"):
        feats = extract_features(s.path, feature_set=feature_set)
        if feats:
            row = {"path": str(s.path), "label": s.label, "group": s.group}
            row.update(feats)
            rows.append(row)

    df = pd.DataFrame(rows)
    feature_names = [c for c in df.columns if c not in ("path", "label", "group")]
    print(f"\n[✓] Total samples loaded: {len(df)}")
    print(f"[✓] Features extracted: {len(feature_names)}")
    print("=" * 70)
    return df, feature_names


# --------------------------------------------------------------------------------------
# Modeling utilities
# --------------------------------------------------------------------------------------
def build_models(requested: Optional[List[str]] = None) -> Dict[str, Pipeline]:
    """
    Returns a dict of model_name -> sklearn Pipeline
    SVM uses StandardScaler; tree models don't need scaling.
    """
    all_candidates: Dict[str, Pipeline] = {
        "random_forest": Pipeline([("clf", RandomForestClassifier(
            n_estimators=300, max_depth=None, n_jobs=-1, class_weight="balanced", random_state=42
        ))]),
        "gradient_boosting": Pipeline([("clf", GradientBoostingClassifier(
            random_state=42
        ))]),
        "svm": Pipeline([("scaler", StandardScaler()), ("clf", SVC(
            kernel="rbf", probability=True, class_weight="balanced", random_state=42
        ))]),
    }
    if HAVE_XGB:
        all_candidates["xgboost"] = Pipeline([("clf", XGBClassifier(
            n_estimators=400, learning_rate=0.05, max_depth=5, subsample=0.9, colsample_bytree=0.9,
            reg_lambda=1.0, random_state=42, n_jobs=4, eval_metric="logloss"
        ))])

    if not requested:
        return all_candidates
    return {k: v for k, v in all_candidates.items() if k in requested}


def evaluate_and_save_artifacts(model_name: str,
                                pipeline: Pipeline,
                                X_test: np.ndarray,
                                y_test: np.ndarray,
                                out_dir: Path,
                                feature_names: List[str]) -> Dict[str, float]:
    y_prob = None
    try:
        y_prob = pipeline.predict_proba(X_test)[:, 1]
    except Exception:
        # Some classifiers may not expose predict_proba (e.g., SVC if probability=False)
        pass
    y_pred = pipeline.predict(X_test)

    acc = float(accuracy_score(y_test, y_pred))
    prec = float(precision_score(y_test, y_pred, zero_division=0))
    rec = float(recall_score(y_test, y_pred, zero_division=0))
    f1 = float(f1_score(y_test, y_pred, zero_division=0))
    auc = float(roc_auc_score(y_test, y_prob)) if y_prob is not None else float("nan")

    print("\n" + "="*70)
    print(f"MODEL EVALUATION: {model_name.upper()}")
    print("="*70 + "\n")
    print(f"Accuracy:  {acc:.4f}")
    print(f"Precision: {prec:.4f}")
    print(f"Recall:    {rec:.4f}")
    print(f"F1-Score:  {f1:.4f}\n")
    print("Classification Report:")
    print(classification_report(y_test, y_pred, target_names=["Wrong","Correct"]))

    # Confusion matrix
    cm = confusion_matrix(y_test, y_pred)
    fig, ax = plt.subplots(figsize=(4, 4))
    im = ax.imshow(cm, cmap="Blues")
    ax.set_title("Confusion Matrix")
    ax.set_xticks([0,1]); ax.set_xticklabels(["Wrong","Correct"])
    ax.set_yticks([0,1]); ax.set_yticklabels(["Wrong","Correct"])
    for (i, j), v in np.ndenumerate(cm):
        ax.text(j, i, f"{v}", ha="center", va="center")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    (out_dir / "confusion_matrix.png").parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_dir / "confusion_matrix.png", dpi=150)
    plt.close(fig)

    # ROC
    if y_prob is not None and not np.isnan(auc):
        fpr, tpr, _ = roc_curve(y_test, y_prob)
        fig, ax = plt.subplots(figsize=(4, 4))
        ax.plot(fpr, tpr, label=f"AUC={auc:.3f}")
        ax.plot([0,1],[0,1],"--", color="gray")
        ax.set_title("ROC Curve"); ax.set_xlabel("FPR"); ax.set_ylabel("TPR"); ax.legend()
        fig.tight_layout()
        fig.savefig(out_dir / "roc_curve.png", dpi=150)
        plt.close(fig)

    # Feature importance (trees); SVM-RBF has no global importance
    try:
        clf = pipeline.named_steps.get("clf", None)
        if clf is None and "clf" in pipeline.named_steps:
            clf = pipeline.named_steps["clf"]

        if hasattr(clf, "feature_importances_"):
            importances = clf.feature_importances_
            order = np.argsort(importances)[::-1]
            topn = min(10, len(importances))
            fig, ax = plt.subplots(figsize=(6, 4))
            ax.barh([feature_names[i] for i in order[:topn]][::-1],
                    importances[order[:topn]][::-1])
            ax.set_title("Feature Importance")
            fig.tight_layout()
            fig.savefig(out_dir / "feature_importance.png", dpi=150)
            plt.close(fig)
            print("\nTop 10 Important Features:")
            for i in order[:topn]:
                print(f"  {feature_names[i]:.<26} {importances[i]:.4f}")
    except Exception:
        pass

    # Save metrics
    metrics = {
        "accuracy": acc, "precision": prec, "recall": rec, "f1_score": f1, "auc": auc
    }
    with open(out_dir / "metrics.json", "w") as f:
        json.dump(metrics, f, indent=2)
    return metrics


def cross_validate_group_aware(model, X, y, groups, n_splits=5):
    """
    Perform GroupKFold cross-validation with automatic adjustment
    if the number of groups < n_splits.
    Returns a DataFrame with per-fold and mean±std results.
    """
    import numpy as np
    import pandas as pd
    from sklearn.model_selection import GroupKFold
    from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score

    # --- Auto-adjust folds based on available groups ---
    unique_groups = np.unique(groups)
    n_groups = len(unique_groups)
    if n_groups < n_splits:
        print(f"[⚠️] Reducing CV folds: only {n_groups} unique groups available, adjusting n_splits to {n_groups}.")
        n_splits = n_groups

    # If there are too few groups, skip CV entirely
    if n_groups < 2:
        print(f"[⚠️] Too few groups ({n_groups}) for GroupKFold. Skipping CV.")
        return pd.DataFrame([{
            "fold": 1,
            "accuracy": np.nan,
            "precision": np.nan,
            "recall": np.nan,
            "f1_score": np.nan,
            "auc": np.nan
        }])

    gkf = GroupKFold(n_splits=n_splits)
    rows = []

    for fold, (train_idx, test_idx) in enumerate(gkf.split(X, y, groups), start=1):
        X_train, X_test = X[train_idx], X[test_idx]
        y_train, y_test = y[train_idx], y[test_idx]

        model.fit(X_train, y_train)
        y_pred = model.predict(X_test)

        # AUC if possible
        try:
            y_prob = model.predict_proba(X_test)[:, 1]
            auc = roc_auc_score(y_test, y_prob)
        except Exception:
            auc = np.nan

        rows.append({
            "fold": fold,
            "accuracy": accuracy_score(y_test, y_pred),
            "precision": precision_score(y_test, y_pred, zero_division=0),
            "recall": recall_score(y_test, y_pred, zero_division=0),
            "f1_score": f1_score(y_test, y_pred, zero_division=0),
            "auc": auc
        })

    cv_df = pd.DataFrame(rows)

    # Add mean ± std summary row
    mean_vals = cv_df.mean(numeric_only=True)
    std_vals = cv_df.std(numeric_only=True, ddof=0)
    summary = {"fold": "mean±std"}
    for metric in ["accuracy", "precision", "recall", "f1_score", "auc"]:
        summary[metric] = f"{mean_vals[metric]:.4f}±{std_vals[metric]:.4f}"
    cv_df = pd.concat([cv_df, pd.DataFrame([summary])], ignore_index=True)

    return cv_df



# --------------------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------------------
def train_ml_pipeline(labeled_data_folder: str,
                      output_dir: str,
                      feature_set: str = "comprehensive",
                      models: Optional[List[str]] = None,
                      test_size: float = 0.2,
                      include_marginal: bool = False,
                      cv_folds: int = 3,
                      group_strategy: str = "auto"
                      ) -> str:
    """
    Trains multiple models with group-aware splitting and 5-fold CV.
    Returns the name of the best model (by CV F1; ties -> test F1).

    Artifacts:
      <output_dir>/<model_name>/
        - model.pkl
        - metrics.json
        - confusion_matrix.png
        - roc_curve.png
        - feature_importance.png (if available)
        - cv_results_<model>.csv
      <output_dir>/model_comparison.csv
      <output_dir>/cv_summary.csv
    """
    out_root = Path(output_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    # 1) Load data + features
    df, feature_names = load_labeled_dataset(labeled_data_folder,
                                             include_marginal=include_marginal,
                                             feature_set=feature_set)
    X = df[feature_names].values.astype(np.float32)
    y = df["label"].values.astype(int)
    groups = df["group"].values

    # 2) Group-aware HOLDOUT split for final evaluation
    gss = GroupShuffleSplit(train_size=1.0 - test_size, random_state=42, n_splits=1)
    tr_idx, te_idx = next(gss.split(X, y, groups=groups))
    X_train, X_test = X[tr_idx], X[te_idx]
    y_train, y_test = y[tr_idx], y[te_idx]
    g_train, g_test = groups[tr_idx], groups[te_idx]
    print(f"\nTrain samples: {len(X_train)}")
    print(f"Test samples:  {len(X_test)}\n")

    # 3) Build model set
    model_zoo = build_models(models)

    # 4) Train/Eval each model + CV
    comparison_rows = []
    cv_summary_rows = []

    best_name = None
    best_cv_f1 = -1.0
    best_test_f1 = -1.0

    for name, pipe in model_zoo.items():
        print("\n" + "#" * 70)
        print(f"# Training: {name.upper()}")
        print("#" * 70 + "\n")

        # 4a) CV on FULL data (group-aware)
        cv_df = cross_validate_group_aware(pipe, X, y, groups, n_splits=cv_folds)
        cv_df.to_csv(out_root / f"cv_results_{name}.csv", index=False)

        # Parse CV mean f1 from the last row
        cv_mean_f1 = float(str(cv_df.iloc[-1]["f1_score"]).split("±")[0]) if "±" in str(cv_df.iloc[-1]["f1_score"]) else float(cv_df.iloc[-1]["f1_score"])

        # 4b) Fit on TRAIN and evaluate on TEST
        pipe.fit(X_train, y_train)
        model_dir = out_root / name
        model_dir.mkdir(parents=True, exist_ok=True)

        metrics = evaluate_and_save_artifacts(name, pipe, X_test, y_test, model_dir, feature_names)

        # Save model
        with open(model_dir / "model.pkl", "wb") as f:
            pickle.dump(pipe, f)
        print(f"\n[✓] Model saved → {model_dir / 'model.pkl'}\n")

        # Comparison row (test metrics + CV)
        row = {
            "accuracy": metrics["accuracy"],
            "precision": metrics["precision"],
            "recall": metrics["recall"],
            "f1_score": metrics["f1_score"],
            "auc": metrics["auc"],
            "cv_f1_mean": cv_mean_f1
        }
        comparison_rows.append(pd.Series(row, name=name))

        # Keep a summary entry for cv_summary.csv
        cv_summary_rows.append({
            "model": name,
            "cv_accuracy": cv_df.iloc[-1]["accuracy"],
            "cv_precision": cv_df.iloc[-1]["precision"],
            "cv_recall": cv_df.iloc[-1]["recall"],
            "cv_f1_score": cv_df.iloc[-1]["f1_score"],
            "cv_auc": cv_df.iloc[-1]["auc"]
        })

        # Track best by CV F1 (tie-breaker: test F1)
        if cv_mean_f1 > best_cv_f1 or (np.isclose(cv_mean_f1, best_cv_f1) and metrics["f1_score"] > best_test_f1):
            best_cv_f1 = cv_mean_f1
            best_test_f1 = metrics["f1_score"]
            best_name = name

    # 5) Save comparison & CV summary
    comp_df = pd.DataFrame(comparison_rows)
    comp_df.index.name = "model"
    comp_df.to_csv(out_root / "model_comparison.csv")
    print("\n" + "=" * 70)
    print("MODEL COMPARISON")
    print("=" * 70)
    try:
        print(comp_df.to_string())
    except Exception:
        pass
    print(f"\n[✓] Comparison saved → {out_root / 'model_comparison.csv'}\n")

    cv_summary_df = pd.DataFrame(cv_summary_rows)
    cv_summary_df.to_csv(out_root / "cv_summary.csv", index=False)

    print(f"🏆 BEST MODEL (by CV F1): {best_name.upper()} (cv_f1_mean={best_cv_f1:.4f})")
    return best_name or "random_forest"


# --------------------------------------------------------------------------------------
# CLI helper (optional)
# --------------------------------------------------------------------------------------
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="SwimSensei Phase-3 ML trainer (group-aware + 5-fold CV)")
    parser.add_argument("--labeled_data_folder", required=True, help="Path with {correct,wrong[,marginal]} subfolders")
    parser.add_argument("--output_dir", required=True, help="Where to write models and reports")
    parser.add_argument("--feature_set", default="comprehensive", choices=["basic","comprehensive","advanced"])
    parser.add_argument("--models", nargs="*", default=["random_forest","gradient_boosting","svm"],
                        help="Subset: random_forest gradient_boosting svm xgboost")
    parser.add_argument("--test_size", type=float, default=0.2)
    parser.add_argument("--include_marginal", action="store_true")
    parser.add_argument("--cv_folds", type=int, default=5)
    args = parser.parse_args()

    best = train_ml_pipeline(
        labeled_data_folder=args.labeled_data_folder,
        output_dir=args.output_dir,
        feature_set=args.feature_set,
        models=args.models,
        test_size=args.test_size,
        include_marginal=args.include_marginal,
        cv_folds=args.cv_folds
    )
    print(f"\n[Done] Best model: {best}")
