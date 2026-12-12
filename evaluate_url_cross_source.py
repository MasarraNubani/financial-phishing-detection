"""Compare frozen URL classifiers on a bounded, domain-disjoint PhreshPhish sample."""

from collections import Counter
import csv
import gzip
import io
import itertools
import json
from pathlib import Path
from urllib.parse import urlsplit

import joblib
import pandas as pd
import requests

from build_url_expansion import PSL, digest, domain_key, download
from build_url_pilot import dataset_urls
from src.url.predict_url import THRESHOLD, get_model
from src.url.url_feature_extractor import FEATURE_NAMES, extract_url_features
from train_url_expansion_experiment import evaluate


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "reports/model_evaluation"
SOURCE = (
    "https://raw.githubusercontent.com/aI-area/PhishDetecting/main/"
    "dataset/PhreshPhish/test_url_metadata.csv.gz"
)
SOURCE_LIMIT = 6000
PER_CLASS = 200


def collect():
    expansion = ROOT / "data/processed/url_expansion"
    prior = pd.concat([pd.read_csv(expansion / f"{split}.csv") for split in ("development", "holdout")])
    excluded_domains = set(prior.domain_group)
    excluded_urls = set(prior.url_sha256) | set(pd.read_csv(OUTPUT / "url_external_pilot.csv").url_sha256)
    old_urls = dataset_urls()
    rows = []
    with requests.Session() as session:
        psl = download(session, PSL, 524288).decode()
        suffixes = {line.strip() for line in psl.splitlines() if line.strip() and not line.startswith("//")}
        for split in ("train", "validation"):
            frame = pd.read_csv(ROOT / "data/processed/url_only" / f"{split}.csv", usecols=["URL"])
            excluded_domains.update(digest(domain_key(urlsplit(url).hostname, suffixes)) for url in frame.URL)
        with session.get(SOURCE, timeout=(8, 25), stream=True, allow_redirects=False) as response:
            response.raise_for_status()
            with gzip.GzipFile(fileobj=response.raw) as compressed, io.TextIOWrapper(compressed, encoding="utf-8-sig") as text:
                for item in itertools.islice(csv.DictReader(text), SOURCE_LIMIT):
                    url = item["url"].strip()
                    label = {"benign": 0, "phish": 1}.get(item["source_label"])
                    fingerprint = digest(url)
                    if label is None or url in old_urls or fingerprint in excluded_urls:
                        continue
                    try:
                        features = extract_url_features(url)
                        parsed = urlsplit(url)
                        domain = digest(domain_key(parsed.hostname, suffixes))
                    except (ValueError, TypeError, AttributeError):
                        continue
                    if domain in excluded_domains:
                        continue
                    rows.append({"url_sha256": fingerprint, "domain_group": domain, "label": label,
                                 "url_form": "root" if parsed.path in ("", "/") and not parsed.query else "deep_or_query",
                                 **features})
    selected = []
    seen = set()
    counts = Counter()
    for row in sorted(rows, key=lambda item: item["url_sha256"]):
        domain, label = row["domain_group"], row["label"]
        if domain in seen or counts[label] >= PER_CLASS:
            continue
        selected.append(row)
        seen.add(domain)
        counts[label] += 1
    if min(counts[0], counts[1]) < 20:
        raise ValueError(f"Insufficient distinct domains for evaluation: {dict(counts)}")
    return pd.DataFrame(selected)


def main():
    frame = collect()
    assert frame.url_sha256.is_unique and frame.domain_group.is_unique
    candidate = joblib.load(OUTPUT / "url_candidate.joblib")
    models = {"deployed": (get_model(), THRESHOLD),
              "candidate": (candidate["model"], candidate["threshold"])}
    results = {}
    for name, (model, threshold) in models.items():
        result = evaluate(model, frame, threshold)
        for form, subset in frame[frame.label.eq(0)].groupby("url_form"):
            scores = model.predict_proba(subset[FEATURE_NAMES])[:, 1].astype(float)
            result[f"benign_{form}"] = {"total": len(subset), "flagged": int((scores >= threshold).sum())}
        results[name] = result
    report = {
        "source": SOURCE, "upstream": "https://huggingface.co/datasets/phreshphish/phreshphish",
        "upstream_version": "eca603e0ecd4f698f8d4d226c088659e72681239",
        "license": "CC BY 4.0", "attribution": "Dalton et al., PhreshPhish (arXiv:2507.10854)",
        "selection": "First 6000 metadata rows, ranked by URL SHA-256 after exclusions. At most one URL per registrable domain and 200 URLs per label.",
        "limitations": "This bounded sample is not a random sample of the full test set or live Gmail traffic. Thresholds are frozen from earlier work.",
        "results": results,
    }
    frame.to_csv(OUTPUT / "url_cross_source_sample.csv", index=False)
    (OUTPUT / "url_cross_source_evaluation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
