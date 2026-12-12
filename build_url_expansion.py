"""Collect labeled URL features for development and domain-disjoint evaluation."""

import bz2
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import io
import ipaddress
import json
from pathlib import Path
import random
from urllib.parse import urljoin, urlsplit, urlunsplit

import pandas as pd
import requests

from build_url_pilot import FEED, dataset_urls
from src.url.url_feature_extractor import extract_url_features


ROOT = Path(__file__).resolve().parent
PSL = "https://publicsuffix.org/list/public_suffix_list.dat"
PHISHTANK = "https://data.phishtank.com/data/online-valid.csv.bz2"
INDEXES = (
    "https://docs.python.org/3/py-modindex.html",
    "https://pandas.pydata.org/docs/reference/index.html",
    "https://numpy.org/doc/stable/reference/index.html",
    "https://scikit-learn.org/stable/api/index.html",
    "https://matplotlib.org/stable/api/index.html",
    "https://docs.djangoproject.com/en/stable/ref/",
    "https://flask.palletsprojects.com/en/stable/",
    "https://nginx.org/en/docs/",
    "https://docs.github.com/en",
    "https://www.postgresql.org/docs/current/index.html",
    "https://sqlite.org/docs.html",
    "https://react.dev/reference/react",
    "https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements",
    "https://learn.microsoft.com/en-us/graph/api/overview",
    "https://docs.docker.com/reference/",
)


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def download(session, url, limit):
    with session.get(url, timeout=(5, 15), stream=True, allow_redirects=False) as response:
        response.raise_for_status()
        if response.status_code != 200:
            raise ValueError(f"Unexpected status {response.status_code}")
        content = bytearray()
        for chunk in response.iter_content(65536):
            content.extend(chunk)
            if len(content) > limit:
                raise ValueError("Download exceeded the size cap")
        return bytes(content)


class Links(HTMLParser):
    def __init__(self, index):
        super().__init__()
        self.index = index
        self.host = urlsplit(index).hostname
        self.urls = set()

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        href = dict(attrs).get("href") or ""
        try:
            link = urlsplit(urljoin(self.index, href))
        except ValueError:
            return
        if (link.scheme == "https" and link.hostname == self.host and link.netloc == self.host
                and link.path not in ("", "/") and not link.query
                and not link.path.lower().endswith((".zip", ".pdf", ".exe", ".gz", ".tar"))):
            self.urls.add(urlunsplit(link._replace(fragment="")))


def domain_key(host, suffixes):
    try:
        return str(ipaddress.ip_address(host))
    except ValueError:
        pass
    labels = host.strip(".").lower().split(".")
    longest = 1
    for index in range(len(labels)):
        suffix = ".".join(labels[index:])
        if "!" + suffix in suffixes:
            longest = len(labels) - index - 1
            break
        if suffix in suffixes or "*." + ".".join(labels[index + 1:]) in suffixes:
            longest = max(longest, len(labels) - index)
    return ".".join(labels[-(longest + 1):])


def build_rows(groups, seed=42):
    by_label = defaultdict(list)
    for key, label in groups:
        by_label[label].append(key)
    holds = set()
    rng = random.Random(seed)
    for keys in by_label.values():
        keys = sorted(keys)
        rng.shuffle(keys)
        if len(keys) < 2:
            raise ValueError("Each label requires at least two independent domain groups")
        holds.update(keys[:max(1, round(len(keys) * 0.25))])
    return [
        ({**row, "split": "holdout" if key in holds else "development"})
        for (key, _), rows in sorted(groups.items()) for row in rows
    ]


def main():
    known = dataset_urls()
    pilot = pd.read_csv(ROOT / "reports/model_evaluation/url_external_pilot.csv")
    excluded_hashes = set(pilot["url_sha256"])
    provenance = {}
    groups = defaultdict(list)
    seen = set()
    with requests.Session() as session:
        session.headers["User-Agent"] = "FinancialPhishingDetection Academic Dataset Builder"
        suffixes = {
            line.split()[0] for line in download(session, PSL, 524288).decode().splitlines()
            if line and not line.startswith("//")
        }

        def add(url, label, source, limit):
            url = url.strip()
            url_hash = digest(url)
            if url in known or url_hash in excluded_hashes or url_hash in seen:
                return
            try:
                features = extract_url_features(url)
                key = digest(domain_key(urlsplit(url).hostname, suffixes))
            except (TypeError, ValueError, AttributeError):
                return
            group = groups[(key, label)]
            if len(group) >= limit:
                return
            seen.add(url_hash)
            group.append({"url_sha256": url_hash, "domain_group": key, "label": label,
                          "source": source, **features})

        for index in INDEXES:
            try:
                payload = download(session, index, 3_145_728)
            except (requests.RequestException, ValueError) as error:
                provenance[index] = {"status": str(error)}
                continue
            parser = Links(index)
            parser.feed(payload.decode("utf-8", errors="replace"))
            for url in sorted(parser.urls, key=digest):
                add(url, 0, index, 80)
            provenance[index] = {"discovered": len(parser.urls), "sha256": hashlib.sha256(payload).hexdigest()}

        feed = download(session, FEED, 262144)
        for url in feed.decode("utf-8-sig").splitlines():
            add(url, 1, "OpenPhish", 5)
        provenance[FEED] = {"sha256": hashlib.sha256(feed).hexdigest()}
        try:
            payload = download(session, PHISHTANK, 2_097_152)
            with bz2.BZ2File(io.BytesIO(payload)) as stream:
                csv_bytes = stream.read(12_582_913)
            if len(csv_bytes) > 12_582_912:
                raise ValueError("Decompressed feed exceeded the size cap")
            for row in csv.DictReader(io.StringIO(csv_bytes.decode("utf-8-sig"))):
                if row["verified"] == "yes" and row["online"] == "yes":
                    add(row["url"], 1, "PhishTank", 5)
            provenance[PHISHTANK] = {"sha256": hashlib.sha256(payload).hexdigest()}
        except (requests.RequestException, OSError, ValueError, KeyError) as error:
            provenance[PHISHTANK] = {"status": str(error)}

    conflicted = {key for key, label in groups if (key, 1 - label) in groups}
    groups = {group: rows for group, rows in groups.items() if group[0] not in conflicted and rows}
    frame = pd.DataFrame(build_rows(groups))
    development, holdout = (frame[frame.split.eq(split)] for split in ("development", "holdout"))
    assert set(development.domain_group).isdisjoint(holdout.domain_group)
    assert frame.url_sha256.is_unique
    output = ROOT / "data/processed/url_expansion"
    output.mkdir(parents=True, exist_ok=True)
    for split, part in (("development", development), ("holdout", holdout)):
        part.to_csv(output / f"{split}.csv", index=False)
    counts = {split: {str(label): int(count) for label, count in Counter(part.label).items()}
              for split, part in (("development", development), ("holdout", holdout))}
    report = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "labels": {"0": "benign official page", "1": "listed phishing"},
        "counts": counts,
        "domain_group_overlap": 0,
        "exact_overlap_with_pilot_or_existing_splits": 0,
        "excluded_conflicting_domain_groups": len(conflicted),
        "sources": provenance,
        "limitations": [
            "Benign examples come from public official documentation indexes, not a representative Inbox sample.",
            "OpenPhish Community Feed is for non-commercial use. Raw phishing URLs are not retained.",
            "A future training run must exclude any original training records whose registrable domain overlaps the new holdout.",
        ],
    }
    (output / "manifest.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"counts": counts, "sources": frame.source.value_counts().to_dict()}))


if __name__ == "__main__":
    main()
