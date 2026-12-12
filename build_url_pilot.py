"""Build a small external URL evaluation set without visiting sampled URLs."""

import argparse
import csv
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd
import requests
from sklearn.metrics import confusion_matrix

from src.url.predict_url import THRESHOLD, get_model
from src.url.url_feature_extractor import FEATURE_NAMES, extract_url_features


ROOT = Path(__file__).resolve().parent
FEED = "https://raw.githubusercontent.com/openphish/public_feed/refs/heads/main/feed.txt"
BENIGN = [
    "https://developers.google.com/workspace/gmail/api/guides/sync",
    "https://support.google.com/mail/answer/8151",
    "https://accounts.google.com/",
    "https://learn.microsoft.com/en-us/graph/api/message-get",
    "https://support.microsoft.com/en-us/windows",
    "https://docs.python.org/3/library/email.html",
    "https://docs.python.org/3/library/sqlite3.html",
    "https://docs.github.com/en/get-started",
    "https://github.com/python/cpython",
    "https://nginx.org/en/docs/",
    "https://nginx.org/en/docs/http/ngx_http_core_module.html",
    "https://support.tiktok.com/en/",
    "https://support.mozilla.org/en-US/products/firefox",
    "https://www.mozilla.org/en-US/firefox/new/",
    "https://en.wikipedia.org/wiki/Phishing",
    "https://www.w3.org/TR/WCAG22/",
    "https://www.nist.gov/cybersecurity",
    "https://www.cisa.gov/secure-our-world",
    "https://scikit-learn.org/stable/modules/calibration.html",
    "https://xgboost.readthedocs.io/en/stable/",
    "https://pandas.pydata.org/docs/user_guide/index.html",
    "https://numpy.org/doc/stable/",
    "https://www.usenix.org/conference/usenixsecurity22",
    "https://archive.ics.uci.edu/dataset/967/phiusiil%2Bphishing%2Burl%2Bdataset",
]


def read_feed():
    with requests.get(FEED, timeout=(5, 15), stream=True) as response:
        response.raise_for_status()
        chunks = []
        length = 0
        for chunk in response.iter_content(chunk_size=8192):
            length += len(chunk)
            if length > 262144:
                raise ValueError("Community feed exceeds the pilot download limit.")
            chunks.append(chunk)
    return b"".join(chunks)


def dataset_urls():
    known = set()
    for split in ("train", "validation", "test"):
        path = ROOT / "data" / "processed" / "url_only" / f"{split}.csv"
        with path.open(encoding="utf-8-sig", newline="") as file:
            known.update(row["URL"].strip() for row in csv.DictReader(file))
    return known


def make_rows(feed, known):
    rows = []
    urls_seen = set(known)
    hosts_seen = set()
    for label, source, urls in (
        (0, "official_public_pages", BENIGN),
        (1, "openphish_community_feed", feed.decode("utf-8-sig").splitlines()),
    ):
        for url in urls:
            url = url.strip()
            if url in urls_seen:
                continue
            try:
                features = extract_url_features(url)
                hostname = urlsplit(url).hostname
            except ValueError:
                continue
            if label == 1 and hostname in hosts_seen:
                continue
            rows.append({
                "url_sha256": hashlib.sha256(url.encode()).hexdigest(),
                "label": label,
                "source": source,
                **features,
            })
            urls_seen.add(url)
            if label == 1:
                hosts_seen.add(hostname)
                if len(hosts_seen) == 24:
                    break
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--feed-file", type=Path, help="Use a locally supplied OpenPhish feed snapshot")
    args = parser.parse_args()
    feed = args.feed_file.read_bytes() if args.feed_file else read_feed()
    rows = make_rows(feed, dataset_urls())
    counts = Counter(row["label"] for row in rows)
    if min(counts[0], counts[1]) < 10:
        raise SystemExit("Too few external examples to create a useful pilot.")
    frame = pd.DataFrame(rows)
    scores = get_model().predict_proba(frame[FEATURE_NAMES])[:, 1].astype(float)
    tn, fp, fn, tp = map(int, confusion_matrix(frame.label, scores >= THRESHOLD, labels=[0, 1]).ravel())
    frame["model_score"] = scores
    frame["model_flag"] = (scores >= THRESHOLD).astype(int)
    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "purpose": "External pilot for diagnosis only",
        "feed": FEED,
        "feed_sha256": hashlib.sha256(feed).hexdigest(),
        "label_definition": {"0": "official benign URL", "1": "OpenPhish-listed URL"},
        "threshold": THRESHOLD,
        "counts": {"benign": counts[0], "phishing": counts[1]},
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
        "false_positive_rate": fp / (fp + tn),
        "phishing_recall": tp / (tp + fn),
        "benign_score_at_least_0_9": int(((frame.label == 0) & (scores >= 0.9)).sum()),
        "limitations": [
            "Official URLs are a curated convenience sample. It contains no private Gmail data.",
            "Positive labels come from the feed. This is not a population estimate.",
            "Exact URL overlap with the original benchmark was excluded. Domain and campaign overlap with the benchmark was not measured.",
            "The sample contains no raw URL strings. The CSV retains feature vectors and URL hashes.",
        ],
    }
    output = ROOT / "reports" / "model_evaluation"
    output.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output / "url_external_pilot.csv", index=False)
    (output / "url_external_pilot.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("counts", "confusion_matrix", "false_positive_rate", "phishing_recall", "benign_score_at_least_0_9")}))


if __name__ == "__main__":
    main()
