"""Review lower thresholds against the deployed transaction model."""
from pathlib import Path

import joblib
import pandas as pd

from src.transaction.predict_transaction import MODEL_DIR, load_model


DATA_DIR = Path(__file__).resolve().parent / "data/processed/transaction_temporal"


def metrics(labels, probabilities, threshold):
    predicted = probabilities >= threshold
    positive = labels == 1
    tp = int((predicted & positive).sum())
    fp = int((predicted & ~positive).sum())
    fn = int((~predicted & positive).sum())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0
    return tp, fp, fn, precision, recall, f1


def show(label, threshold, result):
    tp, fp, fn, precision, recall, f1 = result
    print(
        f"{label}: threshold={threshold:g} TP={tp} FP={fp} FN={fn} "
        f"precision={precision:.4f} recall={recall:.4f} F1={f1:.4f}"
    )


def main():
    model, features = load_model()
    current = float(joblib.load(MODEL_DIR / "threshold.joblib"))

    validation = pd.read_csv(DATA_DIR / "validation.csv")
    labels = validation["Class"].to_numpy()
    probabilities = model.predict_proba(validation[features])[:, 1]
    baseline = metrics(labels, probabilities, current)
    show("Validation / deployed", current, baseline)

    candidates = []
    for step in range(1, 100):
        threshold = step / 100
        if threshold >= current:
            break
        result = metrics(labels, probabilities, threshold)
        if result[0] > baseline[0]:
            candidates.append((threshold, result))

    best = max(candidates, key=lambda item: (item[1][-1], item[0]), default=None)
    selected = current
    if best is not None:
        threshold, result = best
        show("Validation / best lower threshold with more detections", threshold, result)
        if result[-1] >= baseline[-1]:
            selected = threshold

    print(f"Threshold selected on validation: {selected:g}")

    test = pd.read_csv(DATA_DIR / "test.csv")
    result = metrics(test["Class"].to_numpy(), model.predict_proba(test[features])[:, 1], selected)
    show("Test / selected", selected, result)


if __name__ == "__main__":
    main()
