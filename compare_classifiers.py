"""Compare deployed XGBoost artifacts with classifiers fitted on existing training splits."""

import json
from pathlib import Path
from time import perf_counter

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, confusion_matrix, precision_recall_curve, roc_auc_score
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from evaluate_all_models import DATASET_SPLITS, EMAIL_MODEL_DIR, load_evaluations


ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "reports" / "model_evaluation"
SEED = 42


def read_split(task, split, columns, vectorizer):
    directory, target, invert = DATASET_SPLITS[task]
    frame = pd.read_csv(ROOT / "data" / "processed" / directory / f"{split}.csv")
    labels = (frame[target] == 0).astype(int) if invert else frame[target]
    if task == "email":
        features = vectorizer.transform(frame["Email Text"].fillna("").astype(str))
    else:
        features = frame[columns]
    return features, labels.to_numpy()


def select_threshold(task, labels, scores):
    if task == "transaction":
        groups = pd.DataFrame({"score": scores, "tp": labels, "fp": 1 - labels})
        totals = groups.groupby("score")[["tp", "fp"]].sum().sort_index(ascending=False).cumsum()
        eligible = totals[totals["fp"] <= 5].reset_index()
        if eligible.empty:
            return float(np.nextafter(scores.max(), np.inf))
        best = eligible.sort_values(["tp", "fp", "score"], ascending=[False, True, False])
        return float(best.iloc[0]["score"])

    precision, recall, thresholds = precision_recall_curve(labels, scores)
    numerator = 2 * precision[:-1] * recall[:-1]
    denominator = precision[:-1] + recall[:-1]
    f1 = np.divide(numerator, denominator, out=np.zeros_like(numerator), where=denominator > 0)
    return float(thresholds[np.flatnonzero(f1 == f1.max())[-1]])


def metrics(labels, scores, threshold):
    tn, fp, fn, tp = map(int, confusion_matrix(labels, scores >= threshold, labels=[0, 1]).ravel())
    return {
        "threshold": threshold, "tn": tn, "fp": fp, "fn": fn, "tp": tp,
        "precision": tp / (tp + fp) if tp + fp else 0,
        "recall": tp / (tp + fn),
        "f1": 2 * tp / (2 * tp + fp + fn),
        "fpr": fp / (fp + tn), "fnr": fn / (fn + tp),
        "average_precision": float(average_precision_score(labels, scores)),
        "roc_auc": float(roc_auc_score(labels, scores)),
    }


def compare_task(spec):
    task = spec["name"]
    vectorizer = (
        joblib.load(EMAIL_MODEL_DIR / "email_tfidf_vectorizer.joblib")
        if task == "email" else None
    )
    columns = None if task == "email" else list(spec["features"].columns)
    train, train_labels = read_split(task, "train", columns, vectorizer)
    validation, validation_labels = read_split(task, "validation", columns, vectorizer)
    logistic = LogisticRegression(max_iter=500, random_state=SEED)
    candidates = {"Logistic Regression": logistic if task == "email" else make_pipeline(StandardScaler(), logistic)}
    if task == "email":
        candidates["Multinomial Naive Bayes"] = MultinomialNB()
    if task == "url":
        candidates["Random Forest"] = RandomForestClassifier(
            n_estimators=60, max_depth=12, random_state=SEED, n_jobs=2,
        )

    for name, model in {"XGBoost": spec["model"], **candidates}.items():
        if name != "XGBoost":
            model.fit(train, train_labels)
        scores = model.predict_proba(validation)[:, 1].astype(float)
        threshold = select_threshold(task, validation_labels, scores)
        started = perf_counter()
        test_scores = model.predict_proba(spec["features"])[:, 1].astype(float)
        elapsed = perf_counter() - started
        row = {
            "task": task, "classifier": name, "test_predict_seconds": elapsed,
            "validation": metrics(validation_labels, scores, threshold),
            "test": metrics(spec["labels"], test_scores, threshold),
        }
        if name == "XGBoost":
            row["deployed_test"] = metrics(spec["labels"], test_scores, spec["threshold"])
        yield row


def main():
    rows = []
    for specification in load_evaluations():
        print(f"Comparing {specification['name']}", flush=True)
        rows.extend(compare_task(specification))
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "classifier_comparison.json").write_text(
        json.dumps(rows, indent=2) + "\n", encoding="utf-8",
    )
    pd.json_normalize(rows, sep="_").to_csv(OUTPUT_DIR / "classifier_comparison.csv", index=False)


if __name__ == "__main__":
    main()
