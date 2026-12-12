"""Train URL candidates and evaluate the validation-selected candidate once."""

import json
from pathlib import Path
import random
from urllib.parse import urlsplit

import joblib
import numpy as np
import pandas as pd
import requests
from sklearn.metrics import roc_curve
from xgboost import XGBClassifier

from build_url_expansion import PSL, domain_key, download, digest
from compare_classifiers import metrics
from src.url.predict_url import THRESHOLD, get_model
from src.url.url_feature_extractor import FEATURE_NAMES


ROOT = Path(__file__).resolve().parent
EXPANSION = ROOT / "data/processed/url_expansion"
OUTPUT = ROOT / "reports/model_evaluation"
SEED = 42


def split_development(frame):
    validation = set()
    rng = random.Random(SEED)
    for _, rows in frame.groupby("label"):
        domains = sorted(rows.domain_group.unique())
        rng.shuffle(domains)
        validation.update(domains[:max(1, round(len(domains) * 0.25))])
    mask = frame.domain_group.isin(validation)
    return frame.loc[~mask], frame.loc[mask]


def choose_threshold(labels, scores):
    fpr, tpr, thresholds = roc_curve(labels, scores, drop_intermediate=False)
    # Maximize balanced accuracy, then fewer false positives, then higher cutoff.
    best = max(range(len(thresholds)), key=lambda i: (tpr[i] - fpr[i], -fpr[i], thresholds[i]))
    threshold = thresholds[best]
    return float(threshold if np.isfinite(threshold) else np.nextafter(scores.max(), np.inf))


def evaluate(model, frame, threshold=None):
    scores = model.predict_proba(frame[FEATURE_NAMES])[:, 1].astype(float)
    if threshold is None:
        threshold = choose_threshold(frame.label, scores)
    result = metrics(frame.label, scores, threshold)
    result["balanced_accuracy"] = (result["recall"] + 1 - result["fpr"]) / 2
    return result


def fit(frame, validation, weighted):
    class_counts = frame.label.value_counts()
    model = XGBClassifier(
        n_estimators=350, max_depth=5, learning_rate=0.05, subsample=0.85,
        colsample_bytree=0.9, objective="binary:logistic", eval_metric="aucpr",
        early_stopping_rounds=25, scale_pos_weight=float(class_counts[0] / class_counts[1]) if weighted else 1,
        random_state=SEED, n_jobs=4, tree_method="hist",
    )
    model.fit(frame[FEATURE_NAMES], frame.label,
              eval_set=[(validation[FEATURE_NAMES], validation.label)], verbose=False)
    return model


def old_training(excluded_groups):
    with requests.Session() as session:
        raw = download(session, PSL, 524288).decode()
    suffixes = {line.strip() for line in raw.splitlines() if line.strip() and not line.startswith("//")}
    original = pd.read_csv(ROOT / "data/processed/url_only/train.csv")
    groups = original.URL.map(lambda url: digest(domain_key(urlsplit(url).hostname, suffixes)))
    clean = original.loc[~groups.isin(excluded_groups), [*FEATURE_NAMES, "label"]].copy()
    clean["label"] = clean.label.eq(0).astype(int)
    return clean, len(original) - len(clean), digest(raw)


def main():
    development = pd.read_csv(EXPANSION / "development.csv")
    holdout = pd.read_csv(EXPANSION / "holdout.csv")
    train, validation = split_development(development)
    domains = [set(frame.domain_group) for frame in (train, validation, holdout)]
    assert domains[0].isdisjoint(domains[1] | domains[2]) and domains[1].isdisjoint(domains[2])
    original, removed, suffix_list_hash = old_training(domains[1] | domains[2])
    combined = pd.concat([original, train[[*FEATURE_NAMES, "label"]]], ignore_index=True)
    baseline = get_model()
    validation_results = {
        "deployed_at_current_threshold": evaluate(baseline, validation, THRESHOLD),
        "deployed_at_validation_threshold": evaluate(baseline, validation),
    }
    candidates = {}
    for source, frame in (("combined", combined), ("expansion_only", train)):
        for weighted in (False, True):
            name = source + ("_weighted" if weighted else "_unweighted")
            print(f"Training {name}", flush=True)
            candidate = fit(frame, validation, weighted)
            candidates[name] = candidate
            validation_results[name] = evaluate(candidate, validation)

    chosen = max(candidates, key=lambda name: (
        validation_results[name]["balanced_accuracy"], -validation_results[name]["fpr"],
    ))
    selected = candidates[chosen]
    cutoff = validation_results[chosen]["threshold"]
    held_out_results = {
        "deployed_at_current_threshold": evaluate(baseline, holdout, THRESHOLD),
        "deployed_at_validation_threshold": evaluate(baseline, holdout, validation_results["deployed_at_validation_threshold"]["threshold"]),
        chosen: evaluate(selected, holdout, cutoff),
    }
    report = {
        "selection": "Maximum validation balanced accuracy, then lower validation false-positive rate",
        "selected_candidate": chosen,
        "original_training_rows_removed_for_domain_overlap": removed,
        "public_suffix_list_sha256": suffix_list_hash,
        "counts": {name: {str(label): int(count) for label, count in frame.label.value_counts().items()}
                   for name, frame in (("expansion_train", train), ("validation", validation),
                                       ("holdout", holdout), ("combined_train", combined))},
        "domain_counts": {name: len(group) for name, group in zip(("expansion_train", "validation", "holdout"), domains)},
        "validation": validation_results,
        "holdout": held_out_results,
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "url_expansion_experiment.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    joblib.dump({"model": selected, "threshold": cutoff, "feature_names": FEATURE_NAMES},
                OUTPUT / "url_candidate.joblib")
    print(json.dumps({"chosen": chosen, "counts": report["counts"], "holdout": held_out_results}, indent=2))


if __name__ == "__main__":
    main()
