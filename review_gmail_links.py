"""Evaluate URL classifiers locally. Optional reviewed CSV columns: url,label (0 benign, 1 phishing)."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, confusion_matrix
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from compare_classifiers import select_threshold
from src.url.predict_url import THRESHOLD, get_model
from src.url.url_feature_extractor import FEATURE_NAMES, extract_url_features


DATA_DIR = Path(__file__).resolve().parent / "data/processed/url_only"
BENIGN_REFERENCES = [
    "https://www.google.com/", "https://mail.google.com/mail/u/0/",
    "https://support.google.com/mail/", "https://myaccount.google.com/security",
    "https://www.microsoft.com/", "https://support.microsoft.com/en-us/windows",
    "https://github.com/", "https://docs.python.org/3/",
    "https://www.wikipedia.org/", "https://www.mozilla.org/en-US/",
    "https://www.w3.org/", "https://www.nist.gov/",
]


def local_features(urls):
    return pd.DataFrame([extract_url_features(url) for url in urls], columns=FEATURE_NAMES)


def scores(model, features):
    return model.predict_proba(features)[:, 1].astype(float)


def evaluate(name, labels, values, threshold):
    tn, fp, fn, tp = confusion_matrix(labels, values >= threshold, labels=[0, 1]).ravel()
    print(f"{name} threshold={threshold:.6f} TN={tn} FP={fp} FN={fn} TP={tp}")
    if tp + fn:
        print(f"  Recall={tp / (tp + fn):.2%}")
    if tn + fp and tp + fn:
        print(f"  Average precision={average_precision_score(labels, values):.4f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviewed-csv", type=Path)
    args = parser.parse_args()
    train, validation, test = (
        pd.read_csv(DATA_DIR / f"{split}.csv")
        for split in ("train", "validation", "test")
    )
    candidate = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500, random_state=42))
    candidate.fit(train[FEATURE_NAMES], train.label.eq(0).astype(int))
    candidate_threshold = select_threshold(
        "url", validation.label.eq(0).astype(int), scores(candidate, validation[FEATURE_NAMES]),
    )
    datasets = [
        ("Held-out benchmark", local_features(test.URL), test.label.eq(0).astype(int)),
        ("Benign reference smoke check", local_features(BENIGN_REFERENCES), np.zeros(len(BENIGN_REFERENCES), dtype=int)),
    ]
    if args.reviewed_csv:
        reviewed = pd.read_csv(args.reviewed_csv)
        if reviewed.empty or not reviewed.label.isin([0, 1]).all():
            parser.error("The reviewed CSV must contain numeric labels 0 (benign) and 1 (phishing).")
        if reviewed.url.isna().any() or reviewed.url.str.strip().duplicated().any():
            parser.error("The reviewed CSV must contain unique, nonempty URL strings.")
        datasets.append(("Reviewed Gmail links", local_features(reviewed.url.str.strip()), reviewed.label.astype(int)))
    for title, features, labels in datasets:
        print(title)
        evaluate("Deployed XGBoost", labels, scores(get_model(), features), THRESHOLD)
        evaluate("Logistic Regression candidate", labels, scores(candidate, features), candidate_threshold)


if __name__ == "__main__":
    main()
