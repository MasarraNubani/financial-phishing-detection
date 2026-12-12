"""Test URL candidates at validation cutoffs constrained by phishing recall."""

import argparse
import csv
import gzip
import io
import itertools
import json
from pathlib import Path
from urllib.parse import urlsplit

import joblib
import numpy as np
import pandas as pd
import requests
from sklearn.metrics import roc_curve

from build_url_expansion import PSL, digest, domain_key, download
from build_url_pilot import dataset_urls
from evaluate_url_cross_source import SOURCE
from src.url.predict_url import THRESHOLD, get_model
from src.url.url_feature_extractor import FEATURE_NAMES, extract_url_features
from train_url_expansion_experiment import evaluate, fit


ROOT = Path(__file__).resolve().parent
REPORTS = ROOT / "reports/model_evaluation"
BLOCK_SIZE = 6000
LIMITS = {"train": 900, "validation": 300, "test": 300}


def collect(limits=LIMITS, offset=BLOCK_SIZE, previous_domains=()):
    known_urls = dataset_urls()
    prior = pd.read_csv(REPORTS / "url_cross_source_sample.csv")
    rejected = set(prior.domain_group) | set(previous_domains)
    for name in ("development", "holdout"):
        previous = pd.read_csv(ROOT / "data/processed/url_expansion" / f"{name}.csv")
        rejected.update(previous.domain_group)
    groups = {}
    with requests.Session() as session:
        raw = download(session, PSL, 524288).decode()
        suffixes = {line.strip() for line in raw.splitlines() if line.strip() and not line.startswith("//")}
        for split in ("train", "validation"):
            old = pd.read_csv(ROOT / "data/processed/url_only" / f"{split}.csv", usecols=["URL"])
            rejected.update(digest(domain_key(urlsplit(url).hostname, suffixes)) for url in old.URL)
        with session.get(SOURCE, timeout=(8, 30), stream=True, allow_redirects=False) as response:
            response.raise_for_status()
            with gzip.GzipFile(fileobj=response.raw) as compressed, io.TextIOWrapper(compressed, encoding="utf-8-sig") as text:
                reader = csv.DictReader(text)
                for _ in itertools.islice(reader, offset):
                    pass
                for split, limit in limits.items():
                    pool = []
                    for item in itertools.islice(reader, BLOCK_SIZE):
                        url = item["url"].strip()
                        label = {"benign": 0, "phish": 1}.get(item["source_label"])
                        if label is None or url in known_urls:
                            continue
                        try:
                            host = urlsplit(url).hostname
                            domain = digest(domain_key(host, suffixes))
                            features = extract_url_features(url)
                        except (AttributeError, TypeError, ValueError):
                            continue
                        if domain not in rejected:
                            pool.append({"url_sha256": digest(url), "domain_group": domain, "label": label, **features})
                    counts = [0, 0]
                    rows = []
                    for item in sorted(pool, key=lambda row: row["url_sha256"]):
                        domain, label = item["domain_group"], item["label"]
                        if domain in rejected or counts[label] >= limit:
                            continue
                        rejected.add(domain)
                        rows.append(item)
                        counts[label] += 1
                    if min(counts) < 30:
                        raise ValueError(f"Insufficient rows in {split}: {counts}")
                    groups[split] = pd.DataFrame(rows)
    return groups


def constrained_threshold(model, frame, recall_floor):
    scores = model.predict_proba(frame[FEATURE_NAMES])[:, 1].astype(float)
    fp, recall, cutoffs = roc_curve(frame.label, scores, drop_intermediate=False)
    eligible = np.flatnonzero(recall + 1e-10 >= recall_floor)
    choice = min(eligible, key=lambda index: (fp[index], -recall[index], -cutoffs[index]))
    return float(cutoffs[choice])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--follow-up", action="store_true")
    args = parser.parse_args()
    if args.follow_up:
        run_follow_up()
        return
    groups = collect()
    train, validation, test = (groups[split] for split in LIMITS)
    sample = pd.concat(groups, names=["split"]).reset_index(level=0)
    assert sample.domain_group.is_unique
    artifact = joblib.load(REPORTS / "url_candidate.joblib")
    current = artifact["model"]
    baseline_cutoff = artifact["threshold"]
    validation_baseline = evaluate(current, validation, baseline_cutoff)
    recall_floor = validation_baseline["recall"]
    models = {
        "previous_candidate_rethresholded": current,
        "new_source_unweighted": fit(train, validation, False),
        "new_source_weighted": fit(train, validation, True),
    }
    calibration = {}
    for name, model in models.items():
        cutoff = constrained_threshold(model, validation, recall_floor)
        calibration[name] = evaluate(model, validation, cutoff)
    selected = min(calibration, key=lambda name: (calibration[name]["fp"], -calibration[name]["tp"]))
    threshold = calibration[selected]["threshold"]
    test_results = {
        "deployed": evaluate(get_model(), test, THRESHOLD),
        "previous_candidate": evaluate(current, test, baseline_cutoff),
        "selected": evaluate(models[selected], test, threshold),
    }
    report = {
        "source": SOURCE,
        "upstream": "https://huggingface.co/datasets/phreshphish/phreshphish",
        "upstream_version": "eca603e0ecd4f698f8d4d226c088659e72681239",
        "license": "CC BY 4.0", "attribution": "Dalton et al., PhreshPhish (arXiv:2507.10854)",
        "sampling": "Consecutive metadata blocks after the first 6000 rows. One URL per registrable domain with no domain overlap across splits or with previous cross-source sample, expansion domains, or original train/validation domains.",
        "selection": "Minimize validation false positives while matching the previous candidate's validation recall. Break ties by detecting more positives.",
        "selected": selected, "validation_recall_floor": recall_floor,
        "counts": {name: {str(k): int(v) for k, v in frame.label.value_counts().items()} for name, frame in groups.items()},
        "validation_baseline": validation_baseline, "validation": calibration, "test": test_results,
        "limitations": "The test is domain-disjoint from development. It comes from the same source as the new training block and is not representative of Gmail prevalence.",
    }
    sample.to_csv(REPORTS / "url_recall_tradeoff_sample.csv", index=False)
    (REPORTS / "url_recall_tradeoff.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    joblib.dump({"model": models[selected], "threshold": threshold, "feature_names": FEATURE_NAMES},
                REPORTS / "url_recall_tradeoff_candidate.joblib")
    print(json.dumps(report, indent=2))


def run_follow_up():
    prior = pd.read_csv(REPORTS / "url_recall_tradeoff_sample.csv")
    validation = prior[prior.split.eq("validation")]
    previous = joblib.load(REPORTS / "url_candidate.joblib")
    selected = joblib.load(REPORTS / "url_recall_tradeoff_candidate.joblib")
    prior_recall = evaluate(previous["model"], validation, previous["threshold"])["recall"]
    target = min(1.0, prior_recall + 0.05)
    threshold = constrained_threshold(selected["model"], validation, target)
    validation_result = evaluate(selected["model"], validation, threshold)
    fresh = collect({"follow_up": 300}, offset=4 * BLOCK_SIZE, previous_domains=prior.domain_group)["follow_up"]
    assert set(fresh.domain_group).isdisjoint(prior.domain_group)
    results = {
        "deployed": evaluate(get_model(), fresh, THRESHOLD),
        "previous_candidate": evaluate(previous["model"], fresh, previous["threshold"]),
        "new_model_previous_cutoff": evaluate(selected["model"], fresh, selected["threshold"]),
        "new_model_recall_margin_cutoff": evaluate(selected["model"], fresh, threshold),
    }
    report = {
        "source": SOURCE, "upstream": "https://huggingface.co/datasets/phreshphish/phreshphish",
        "attribution": "Dalton et al., PhreshPhish (arXiv:2507.10854), CC BY 4.0",
        "sampling": "Metadata indices 24000–29999, domain-disjoint from all earlier tuning splits and samples.",
        "validation_recall_target": target,
        "selection": "Add five percentage points to the previous candidate's validation recall, then minimize validation false positives.",
        "validation": validation_result, "test": results,
    }
    fresh.to_csv(REPORTS / "url_recall_followup_sample.csv", index=False)
    (REPORTS / "url_recall_followup.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
