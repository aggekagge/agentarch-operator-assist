"""Reproducible detection of labeled failures in AI4I sensor records."""

import csv
from pathlib import Path

from sklearn.feature_extraction import DictVectorizer
from sklearn.metrics import confusion_matrix, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.tree import DecisionTreeClassifier


DATASET = Path(__file__).resolve().parent / "data" / "ai4i2020.csv"
SENSORS = (
    "Air temperature [K]",
    "Process temperature [K]",
    "Rotational speed [rpm]",
    "Torque [Nm]",
    "Tool wear [min]",
)
TARGET = "Machine failure"
SEED = 42


def load_records(path):
    if not path.is_file():
        raise FileNotFoundError(f"Dataset missing. Expected CSV at {path.resolve()}")
    records, labels = [], []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        missing = {"Type", *SENSORS, TARGET} - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Missing columns in {path}: {sorted(missing)}")
        for row in reader:
            records.append({"Type": row["Type"], **{k: float(row[k]) for k in SENSORS}})
            labels.append(int(row[TARGET]))
    return records, labels


def evaluate_detector(path):
    records, labels = load_records(path)
    train, test = train_test_split(
        range(len(records)), test_size=0.2, stratify=labels, random_state=SEED
    )
    model = make_pipeline(
        DictVectorizer(sparse=False),
        DecisionTreeClassifier(
            max_depth=6, min_samples_leaf=10, class_weight="balanced", random_state=SEED
        ),
    )
    model.fit([records[i] for i in train], [labels[i] for i in train])
    predictions = model.predict([records[i] for i in test])
    actual = [labels[i] for i in test]
    matrix = confusion_matrix(actual, predictions, labels=[0, 1])
    tn, fp = matrix[0]
    metrics = {
        "task": "detection of labeled failures",
        "seed": SEED,
        "train_rows": len(train),
        "test_rows": len(test),
        "precision": float(precision_score(actual, predictions, zero_division=0)),
        "recall": float(recall_score(actual, predictions, zero_division=0)),
        "false_positive_rate": float(fp / (tn + fp)),
        "confusion_matrix_labels": [0, 1],
        "confusion_matrix_actual_by_predicted": matrix.tolist(),
    }
    replay = [(i + 1, records[i], bool(flag)) for i, flag in zip(test, predictions)]
    return metrics, replay
