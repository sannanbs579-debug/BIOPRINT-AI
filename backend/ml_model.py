"""Train and inspect an experimental nail-feature classifier.

Training is deliberately guarded. It requires a verified, explicitly labelled
nail_training.csv and must never be trained on fabricated labels or treated as
a clinical diagnostic model.
"""

import argparse
import csv
from datetime import datetime
import math
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
FEATURE_CSV_PATH = BASE_DIR / "dataset" / "processed_images" / "nail_features.csv"
DATASET_PATH = BASE_DIR / "dataset" / "processed_images" / "nail_training.csv"
MODEL_PATH = BASE_DIR / "models" / "nail_classifier.joblib"
FEATURE_COLUMNS = ["B", "G", "R", "H", "S", "V"]
LABEL_COLUMN = "label"


def _parse_float(value):
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def inspect_training_csv(path=DATASET_PATH):
    """Inspect training CSV rows, missing values, and label completeness."""
    path = Path(path)
    info = {
        "exists": path.is_file(),
        "total_rows": 0,
        "labelled_rows": 0,
        "unlabelled_rows": 0,
        "missing_feature_rows": 0,
        "distinct_labels": [],
        "ready_for_training": False,
        "validation_message": "",
    }
    if not info["exists"]:
        info["validation_message"] = (
            "Training CSV not found. Copy nail_training_template.csv to "
            "nail_training.csv and populate verified labels."
        )
        return info

    try:
        with open(path, "r", newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            fieldnames = list(reader.fieldnames or [])
            required = FEATURE_COLUMNS + [LABEL_COLUMN]
            missing_cols = [col for col in required if col not in fieldnames]
            if missing_cols:
                info["validation_message"] = (
                    "Training CSV is missing required columns: " + ", ".join(missing_cols)
                )
                return info

            rows = list(reader)
    except Exception as exc:
        info["validation_message"] = f"Could not read training CSV: {exc}"
        return info

    info["total_rows"] = len(rows)
    if not rows:
        info["validation_message"] = "Training CSV contains zero rows."
        return info

    label_counts = {}
    for row in rows:
        if any(_parse_float(row.get(col)) is None for col in FEATURE_COLUMNS):
            info["missing_feature_rows"] += 1
        lbl = (row.get(LABEL_COLUMN) or "").strip()
        if lbl:
            info["labelled_rows"] += 1
            label_counts[lbl] = label_counts.get(lbl, 0) + 1
        else:
            info["unlabelled_rows"] += 1

    info["distinct_labels"] = sorted(label_counts.keys())

    if info["missing_feature_rows"] > 0:
        info["validation_message"] = "Training CSV has blank or non-numeric feature values."
    elif info["unlabelled_rows"] > 0:
        info["validation_message"] = "Every training row needs a non-empty verified label."
    elif len(label_counts) < 2:
        info["validation_message"] = "At least two distinct verified project labels are required."
    elif min(label_counts.values()) < 2:
        info["validation_message"] = "Each label needs at least two rows for a stratified holdout."
    elif info["total_rows"] < 8:
        info["validation_message"] = "At least eight labelled rows are required for a basic holdout demo."
    else:
        info["ready_for_training"] = True
        info["validation_message"] = (
            f"Validated {info['labelled_rows']} labelled rows across "
            f"{len(info['distinct_labels'])} classes."
        )

    return info


def get_ml_status(
    feature_path=FEATURE_CSV_PATH,
    training_path=DATASET_PATH,
    model_path=MODEL_PATH,
):
    """Return an honest, live inspection summary of ML data and model state."""
    feature_path = Path(feature_path)
    model_path = Path(model_path)

    feature_count = 0
    feature_missing_values = 0
    if feature_path.is_file():
        try:
            with open(feature_path, "r", newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                for row in reader:
                    feature_count += 1
                    for col in FEATURE_COLUMNS:
                        if not (row.get(col) or "").strip():
                            feature_missing_values += 1
                            break
        except (OSError, csv.Error):
            feature_count = 0

    training_info = inspect_training_csv(training_path)

    model_trained = False
    model_metadata = {}
    if model_path.is_file():
        try:
            import joblib

            saved = joblib.load(model_path)
            if isinstance(saved, dict) and "model" in saved:
                model_trained = True
                model_metadata = {
                    "labels": saved.get("labels", []),
                    "accuracy": saved.get("accuracy"),
                    "test_rows": saved.get("test_rows"),
                    "train_rows": saved.get("train_rows"),
                    "trained_at": saved.get("trained_at"),
                }
        except Exception:
            model_trained = False

    return {
        "feature_count": feature_count,
        "feature_missing_values": feature_missing_values,
        "training_file_exists": training_info["exists"],
        "training_total_rows": training_info["total_rows"],
        "labelled_count": training_info["labelled_rows"],
        "unlabelled_count": training_info["unlabelled_rows"],
        "missing_feature_rows": training_info["missing_feature_rows"],
        "distinct_labels": training_info["distinct_labels"],
        "ready_for_training": training_info["ready_for_training"],
        "validation_message": training_info["validation_message"],
        "model_trained": model_trained,
        "model_metadata": model_metadata,
        "feature_columns": FEATURE_COLUMNS,
    }


def load_dataset(path=DATASET_PATH):
    """Load validated, explicitly labelled feature rows for model training."""
    import pandas as pd

    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(
            f"Training file not found: {path}. Copy nail_training_template.csv to "
            "nail_training.csv and fill the label column using verified project labels."
        )

    data = pd.read_csv(path)
    required = FEATURE_COLUMNS + [LABEL_COLUMN]
    missing = [column for column in required if column not in data.columns]
    if missing:
        raise ValueError("Training CSV is missing columns: " + ", ".join(missing))
    if data.empty:
        raise ValueError("Training CSV has no rows.")
    if data[required].isnull().any().any():
        raise ValueError("Training CSV has blank feature values or labels.")

    for column in FEATURE_COLUMNS:
        data[column] = pd.to_numeric(data[column], errors="coerce")
    if data[FEATURE_COLUMNS].isnull().any().any():
        raise ValueError("All six feature columns must contain numeric values.")
    if not all(
        math.isfinite(float(value)) for value in data[FEATURE_COLUMNS].to_numpy().ravel()
    ):
        raise ValueError("Feature columns contain non-finite values.")

    data[LABEL_COLUMN] = (
        data[LABEL_COLUMN]
        .astype(object)
        .where(data[LABEL_COLUMN].notna(), "")
        .astype(str)
        .str.strip()
    )
    if (data[LABEL_COLUMN] == "").any():
        raise ValueError("Every training row needs a non-empty verified label.")
    if data[LABEL_COLUMN].nunique() < 2:
        raise ValueError("At least two distinct verified project labels are required.")

    counts = data[LABEL_COLUMN].value_counts()
    if counts.min() < 2:
        raise ValueError("Each label needs at least two rows for a stratified holdout.")
    if len(data) < 8:
        raise ValueError("At least eight labelled rows are required for a basic holdout demo.")

    return data


def train_model(path=DATASET_PATH, model_path=MODEL_PATH):
    """Train a small SVM pipeline and save it after a stratified holdout check."""
    import joblib
    from sklearn.metrics import accuracy_score, classification_report
    from sklearn.model_selection import train_test_split
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.svm import SVC

    data = load_dataset(path)
    features = data[FEATURE_COLUMNS]
    labels = data[LABEL_COLUMN]
    test_count = max(int(math.ceil(len(data) * 0.25)), labels.nunique())
    if len(data) - test_count < labels.nunique():
        raise ValueError("Not enough rows per label for a stratified train/test split.")

    x_train, x_test, y_train, y_test = train_test_split(
        features,
        labels,
        test_size=test_count,
        random_state=42,
        stratify=labels,
    )
    model = make_pipeline(
        StandardScaler(),
        SVC(kernel="rbf", class_weight="balanced", random_state=42),
    )
    model.fit(x_train, y_train)
    predictions = model.predict(x_test)

    accuracy = round(float(accuracy_score(y_test, predictions)), 4)
    report = classification_report(y_test, predictions, zero_division=0)
    print(f"Holdout accuracy: {accuracy:.3f} ({len(y_test)} test rows)")
    print(report)
    if len(data) < 40 or labels.value_counts().min() < 10:
        print(
            "Warning: small dataset yields exploratory metrics only; "
            "do not use for clinical decisions."
        )

    model_path = Path(model_path)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "model": model,
            "feature_columns": FEATURE_COLUMNS,
            "labels": sorted(labels.unique()),
            "accuracy": accuracy,
            "test_rows": int(len(y_test)),
            "train_rows": int(len(x_train)),
            "trained_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        },
        model_path,
    )
    print(f"Experimental model saved to: {model_path}")
    return model, accuracy


def predict_features(features, model_path=MODEL_PATH):
    """Return a project label for one six-feature mapping using a saved model."""
    import joblib

    model_path = Path(model_path)
    if not model_path.is_file():
        raise FileNotFoundError("No trained model exists. Train it from labelled data first.")
    saved = joblib.load(model_path)
    columns = saved["feature_columns"]
    try:
        values = [float(features[column]) for column in columns]
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("Prediction needs numeric B, G, R, H, S, and V features.") from error
    if not all(math.isfinite(value) for value in values):
        raise ValueError("Prediction features must be finite numbers.")
    prediction = saved["model"].predict([values])[0]
    return str(prediction)


def main():
    parser = argparse.ArgumentParser(description="Experimental BioPrint-AI nail feature model")
    parser.add_argument(
        "--train",
        action="store_true",
        help="train only when a labelled nail_training.csv is ready",
    )
    args = parser.parse_args()

    if not args.train:
        status = get_ml_status()
        print(f"Feature CSV rows: {status['feature_count']}")
        print(f"Training CSV exists: {status['training_file_exists']}")
        print(f"Labelled rows: {status['labelled_count']} / {status['training_total_rows']}")
        print(f"Model trained: {status['model_trained']}")
        print(f"Status: {status['validation_message']}")
        return

    try:
        train_model()
    except (FileNotFoundError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
