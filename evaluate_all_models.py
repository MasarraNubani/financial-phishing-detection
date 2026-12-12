"""Reproduce the four original benchmark evaluations.

This includes the historical PhiUSIIL URL model. The newer URL deployment
is evaluated separately on the PhreshPhish follow-up set.
"""

from __future__ import annotations

import csv
import json
import time
from pathlib import Path

import joblib
import matplotlib
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)

matplotlib.use("Agg")
from matplotlib import pyplot as plt

from src.email.predict_email import MODEL_DIR as EMAIL_MODEL_DIR
from src.email.predict_email import THRESHOLD as EMAIL_THRESHOLD
from src.login.predict_login import MODEL_DIR as LOGIN_MODEL_DIR
from src.login.predict_login import THRESHOLD as LOGIN_THRESHOLD
from src.transaction.predict_transaction import FEATURE_DIR as TRANSACTION_FEATURE_DIR
from src.transaction.predict_transaction import MODEL_DIR as TRANSACTION_MODEL_DIR
from src.url.predict_url import MODEL_PATH as URL_MODEL_PATH
from src.url.predict_url import THRESHOLD as URL_THRESHOLD
from src.url.url_feature_extractor import FEATURE_NAMES as URL_FEATURE_NAMES


ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "reports" / "model_evaluation"

DATASET_SPLITS = {
    "email": ("email_grouped_splits", "label", False),
    "url": ("url_only", "label", True),
    "login": ("logon_v2", "label", False),
    "transaction": ("transaction_temporal", "Class", False),
}


def load_evaluations():
    """Yield deployed model inputs without fitting preprocessing on test data."""
    email_test = pd.read_csv(
        ROOT / "data/processed/email_grouped_splits/test.csv"
    )
    email_vectorizer = joblib.load(
        EMAIL_MODEL_DIR / "email_tfidf_vectorizer.joblib"
    )
    yield {
        "name": "email",
        "dataset": "Phishing_Email (cleaned and near-duplicate grouped)",
        "model": joblib.load(EMAIL_MODEL_DIR / "email_xgboost_model.joblib"),
        "features": email_vectorizer.transform(
            email_test["Email Text"].fillna("").astype(str)
        ),
        "labels": email_test["label"].astype(int).to_numpy(),
        "threshold": EMAIL_THRESHOLD,
        "split_strategy": "Stratified group split by near-duplicate email group",
        "balancing": "None (unweighted XGBoost)",
        "positive_label": "phishing email",
    }

    url_test = pd.read_csv(ROOT / "data/processed/url_only/test.csv")
    yield {
        "name": "url",
        "dataset": "PhiUSIIL Phishing URL Dataset",
        "model": joblib.load(URL_MODEL_PATH),
        "features": url_test[URL_FEATURE_NAMES],
        # The source dataset uses 0 for phishing. The deployed model uses 1.
        "labels": (url_test["label"] == 0).astype(int).to_numpy(),
        "threshold": URL_THRESHOLD,
        "split_strategy": "Held-out hostname group split",
        "balancing": "None (unweighted XGBoost)",
        "positive_label": "phishing URL",
    }

    login_test = pd.read_csv(ROOT / "data/processed/logon_v2/test.csv")
    login_features = joblib.load(LOGIN_MODEL_DIR / "feature_names.joblib")
    yield {
        "name": "login",
        "dataset": "CERT R1 logon events with rule-derived labels",
        "model": joblib.load(LOGIN_MODEL_DIR / "logon_xgboost.joblib"),
        "features": login_test[login_features],
        "labels": login_test["label"].astype(int).to_numpy(),
        "threshold": LOGIN_THRESHOLD,
        "split_strategy": "Temporal split",
        "balancing": "XGBoost scale_pos_weight on training data",
        "positive_label": "rule-labeled suspicious login",
    }

    transaction_test = pd.read_csv(
        ROOT / "data/processed/transaction_temporal/test.csv"
    )
    transaction_features = joblib.load(
        TRANSACTION_FEATURE_DIR / "feature_names.joblib"
    )
    yield {
        "name": "transaction",
        "dataset": "Credit Card Fraud Detection dataset",
        "model": joblib.load(
            TRANSACTION_MODEL_DIR / "transaction_unweighted.joblib"
        ),
        "features": transaction_test[transaction_features],
        "labels": transaction_test["Class"].astype(int).to_numpy(),
        "threshold": float(
            joblib.load(TRANSACTION_MODEL_DIR / "threshold.joblib")
        ),
        "split_strategy": "Temporal split",
        "balancing": "None (unweighted XGBoost selected on validation data)",
        "positive_label": "fraudulent transaction",
    }


def safe_ratio(numerator, denominator):
    return float(numerator / denominator) if denominator else 0.0


def calculate_metrics(specification):
    labels = specification["labels"]
    started = time.perf_counter()
    probabilities = specification["model"].predict_proba(
        specification["features"]
    )[:, 1]
    elapsed = time.perf_counter() - started
    predictions = (probabilities >= specification["threshold"]).astype(int)

    tn, fp, fn, tp = confusion_matrix(
        labels, predictions, labels=[0, 1]
    ).ravel()
    negative_count = int((labels == 0).sum())
    positive_count = int((labels == 1).sum())

    result = {
        "model": specification["name"],
        "dataset": specification["dataset"],
        "split": "held-out test",
        "split_strategy": specification["split_strategy"],
        "positive_label": specification["positive_label"],
        "balancing": specification["balancing"],
        "threshold": float(specification["threshold"]),
        "samples": int(len(labels)),
        "negative_samples": negative_count,
        "positive_samples": positive_count,
        "positive_percentage": safe_ratio(positive_count * 100, len(labels)),
        "imbalance_ratio": safe_ratio(
            max(negative_count, positive_count), min(negative_count, positive_count)
        ),
        "accuracy": float(accuracy_score(labels, predictions)),
        "precision": float(precision_score(labels, predictions, zero_division=0)),
        "recall": float(recall_score(labels, predictions, zero_division=0)),
        "f1": float(f1_score(labels, predictions, zero_division=0)),
        "macro_f1": float(f1_score(labels, predictions, average="macro")),
        "weighted_f1": float(f1_score(labels, predictions, average="weighted")),
        "balanced_accuracy": float(balanced_accuracy_score(labels, predictions)),
        "roc_auc": float(roc_auc_score(labels, probabilities)),
        "pr_auc_average_precision": float(
            average_precision_score(labels, probabilities)
        ),
        "specificity": safe_ratio(tn, tn + fp),
        "false_positive_rate": safe_ratio(fp, fp + tn),
        "false_negative_rate": safe_ratio(fn, fn + tp),
        "true_negative": int(tn),
        "false_positive": int(fp),
        "false_negative": int(fn),
        "true_positive": int(tp),
        "inference_seconds": elapsed,
        "average_inference_milliseconds": safe_ratio(elapsed * 1000, len(labels)),
    }
    return result, probabilities, predictions


def save_confusion_matrix(result):
    matrix = np.array([
        [result["true_negative"], result["false_positive"]],
        [result["false_negative"], result["true_positive"]],
    ])
    figure, axis = plt.subplots(figsize=(5.2, 4.4))
    image = axis.imshow(matrix, cmap="Blues")
    for row in range(2):
        for column in range(2):
            axis.text(column, row, f"{matrix[row, column]:,}", ha="center", va="center")
    axis.set_xticks([0, 1], labels=["Predicted negative", "Predicted positive"])
    axis.set_yticks([0, 1], labels=["Actual negative", "Actual positive"])
    axis.set_title(f"{result['model'].title()} confusion matrix")
    figure.colorbar(image, ax=axis)
    figure.tight_layout()
    figure.savefig(OUTPUT_DIR / f"{result['model']}_confusion_matrix.png", dpi=160)
    plt.close(figure)


def save_curves(result, labels, probabilities):
    false_positive_rate, true_positive_rate, _ = roc_curve(labels, probabilities)
    precision, recall, _ = precision_recall_curve(labels, probabilities)
    figure, axes = plt.subplots(1, 2, figsize=(10.5, 4.4))
    axes[0].plot(false_positive_rate, true_positive_rate)
    axes[0].plot([0, 1], [0, 1], linestyle="--", color="gray")
    axes[0].set(xlabel="False positive rate", ylabel="True positive rate",
                title=f"ROC curve (AUC {result['roc_auc']:.4f})")
    axes[1].plot(recall, precision)
    axes[1].axhline(result["positive_samples"] / result["samples"],
                    linestyle="--", color="gray")
    axes[1].set(xlabel="Recall", ylabel="Precision",
                title=f"Precision-recall curve (AP {result['pr_auc_average_precision']:.4f})")
    figure.suptitle(result["model"].title())
    figure.tight_layout()
    figure.savefig(OUTPUT_DIR / f"{result['model']}_roc_pr_curves.png", dpi=160)
    plt.close(figure)


def save_class_distribution(results):
    names = [result["model"].title() for result in results]
    negatives = [result["negative_samples"] for result in results]
    positives = [result["positive_samples"] for result in results]
    positions = np.arange(len(names))
    figure, axis = plt.subplots(figsize=(8.5, 4.8))
    axis.bar(positions - 0.18, negatives, 0.36, label="Negative")
    axis.bar(positions + 0.18, positives, 0.36, label="Positive")
    axis.set_yscale("log")
    axis.set_xticks(positions, names)
    axis.set_ylabel("Held-out test samples (log scale)")
    axis.set_title("Class distribution by detector")
    axis.legend()
    figure.tight_layout()
    figure.savefig(OUTPUT_DIR / "test_class_distribution.png", dpi=160)
    plt.close(figure)


def collect_split_distributions():
    rows = []
    for model_name, (directory, target, invert) in DATASET_SPLITS.items():
        for split in ("train", "validation", "test"):
            frame = pd.read_csv(
                ROOT / "data/processed" / directory / f"{split}.csv",
                usecols=[target],
            )
            labels = (frame[target] == 0).astype(int) if invert else frame[target].astype(int)
            negative = int((labels == 0).sum())
            positive = int((labels == 1).sum())
            rows.append({
                "model": model_name,
                "split": split,
                "samples": int(len(labels)),
                "negative_samples": negative,
                "positive_samples": positive,
                "negative_percentage": safe_ratio(negative * 100, len(labels)),
                "positive_percentage": safe_ratio(positive * 100, len(labels)),
                "imbalance_ratio": safe_ratio(max(negative, positive), min(negative, positive)),
            })
    return rows


def save_training_distribution(distributions):
    training = [row for row in distributions if row["split"] == "train"]
    positions = np.arange(len(training))
    figure, axis = plt.subplots(figsize=(8.5, 4.8))
    axis.bar(
        positions - 0.18,
        [row["negative_samples"] for row in training],
        0.36,
        label="Negative",
    )
    axis.bar(
        positions + 0.18,
        [row["positive_samples"] for row in training],
        0.36,
        label="Positive",
    )
    axis.set_yscale("log")
    axis.set_xticks(positions, [row["model"].title() for row in training])
    axis.set_ylabel("Training samples (log scale)")
    axis.set_title("Original training distribution")
    axis.legend()
    figure.tight_layout()
    figure.savefig(OUTPUT_DIR / "training_class_distribution.png", dpi=160)
    plt.close(figure)


def save_markdown_report(results, distributions):
    lines = [
        "# Consolidated Classifier Evaluation",
        "",
        "This report evaluates the exact deployed model artifacts on their held-out test sets. "
        "Thresholds were selected before this evaluation. No preprocessing was fitted and no "
        "resampling was performed on validation or test data.",
        "",
        "## Test metrics",
        "",
        "| Model | Threshold | Precision | Recall | F1 | Macro F1 | Balanced accuracy | ROC-AUC | PR-AUC | FPR | FNR | FP | FN |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for result in results:
        lines.append(
            f"| {result['model'].title()} | {result['threshold']:.6f} | "
            f"{result['precision']:.4f} | {result['recall']:.4f} | "
            f"{result['f1']:.4f} | {result['macro_f1']:.4f} | "
            f"{result['balanced_accuracy']:.4f} | {result['roc_auc']:.4f} | "
            f"{result['pr_auc_average_precision']:.4f} | "
            f"{result['false_positive_rate']:.6f} | "
            f"{result['false_negative_rate']:.4f} | "
            f"{result['false_positive']} | {result['false_negative']} |"
        )

    lines.extend([
        "",
        "## Dataset distributions",
        "",
        "| Model | Split | Samples | Negative | Positive | Positive % | Imbalance ratio |",
        "|---|---|---:|---:|---:|---:|---:|",
    ])
    for row in distributions:
        lines.append(
            f"| {row['model'].title()} | {row['split']} | {row['samples']} | "
            f"{row['negative_samples']} | {row['positive_samples']} | "
            f"{row['positive_percentage']:.3f}% | {row['imbalance_ratio']:.2f}:1 |"
        )

    lines.extend([
        "",
        "## Balancing and methodological notes",
        "",
        "- Email, URL, and transaction deployment models use unweighted XGBoost. Their training row counts remain unchanged.",
        "- Login uses cost-sensitive XGBoost with `scale_pos_weight` calculated from its training split. Class weighting does not add or remove rows.",
        "- Login ground truth is derived from deterministic behavioral rules. Its metrics measure agreement with those rules rather than independently verified compromises.",
        "- The transaction test split contains 52 fraud cases, so one case changes recall by about 1.92 percentage points.",
        "- Reported latency covers local batch `predict_proba` calls. It excludes loading, collection, and feature extraction.",
        "",
        "Confusion matrices and ROC/precision-recall plots are stored beside this report.",
        "",
    ])
    (OUTPUT_DIR / "evaluation_report.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    results = []
    for specification in load_evaluations():
        result, probabilities, _ = calculate_metrics(specification)
        results.append(result)
        save_confusion_matrix(result)
        save_curves(result, specification["labels"], probabilities)
        print(
            f"{result['model']}: F1={result['f1']:.4f}, "
            f"PR-AUC={result['pr_auc_average_precision']:.4f}, "
            f"FP={result['false_positive']}, FN={result['false_negative']}"
        )

    save_class_distribution(results)
    distributions = collect_split_distributions()
    save_training_distribution(distributions)
    payload = {
        "methodology": {
        "models": "Original benchmark model artifacts, including the historical PhiUSIIL URL model",
        "thresholds": "Thresholds selected before each original benchmark evaluation",
            "test_policy": "Held-out sets are evaluated without fitting or threshold tuning",
            "latency_note": "Latency measures local batch predict_proba only and excludes data loading and feature extraction",
            "limitations": [
                "Login labels are derived from deterministic behavioral rules rather than independently verified attacks.",
                "Transaction test data contains only 52 positive samples.",
                "Latency depends on the local machine and batch size.",
            ],
        },
        "results": results,
        "class_distributions": distributions,
    }
    (OUTPUT_DIR / "evaluation_results.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )
    columns = list(results[0])
    with (OUTPUT_DIR / "evaluation_results.csv").open(
        "w", newline="", encoding="utf-8"
    ) as output:
        writer = csv.DictWriter(output, fieldnames=columns)
        writer.writeheader()
        writer.writerows(results)

    distribution_columns = list(distributions[0])
    with (OUTPUT_DIR / "class_distributions.csv").open(
        "w", newline="", encoding="utf-8"
    ) as output:
        writer = csv.DictWriter(output, fieldnames=distribution_columns)
        writer.writeheader()
        writer.writerows(distributions)

    save_markdown_report(results, distributions)

    print(f"Results saved to {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
