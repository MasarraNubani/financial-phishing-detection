
from pathlib import Path
import sys

import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src" / "url"))

from url_feature_extractor import FEATURE_NAMES, extract_url_features

INPUT_PATH = PROJECT_ROOT / "data/raw/urls/PhiUSIIL_Phishing_URL_Dataset.csv"
OUTPUT_DIR = PROJECT_ROOT / "data/processed/url_only"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

RANDOM_STATE = 42


def main():
    df = pd.read_csv(INPUT_PATH, usecols=["URL", "label"])

    # Remove exact duplicate URLs before splitting.
    df = df.drop_duplicates(subset=["URL"]).reset_index(drop=True)

    # Use the same extraction logic for training and inference.
    records = []
    invalid_urls = 0

    for url, label in zip(df["URL"], df["label"]):
        try:
            features = extract_url_features(url)
            features["URL"] = url
            features["label"] = label

            from urllib.parse import urlsplit
            features["hostname"] = urlsplit(url).hostname.lower()

            records.append(features)
        except (ValueError, TypeError, AttributeError):
            invalid_urls += 1

    data = pd.DataFrame(records)

    # First split: 70% train, 30% temporary.
    splitter = GroupShuffleSplit(
        n_splits=1, test_size=0.30, random_state=RANDOM_STATE
    )

    train_idx, temp_idx = next(
        splitter.split(
            data,
            y=data["label"],
            groups=data["hostname"]
        )
    )

    train = data.iloc[train_idx].copy()
    temp = data.iloc[temp_idx].copy()

    # Second split: divide temporary data into validation and test.
    splitter2 = GroupShuffleSplit(
        n_splits=1, test_size=0.50, random_state=RANDOM_STATE
    )

    val_idx, test_idx = next(
        splitter2.split(
            temp,
            y=temp["label"],
            groups=temp["hostname"]
        )
    )

    val = temp.iloc[val_idx].copy()
    test = temp.iloc[test_idx].copy()

    for name, subset in [
        ("train", train),
        ("validation", val),
        ("test", test)
    ]:
        path = OUTPUT_DIR / f"{name}.csv"
        subset.to_csv(path, index=False)

        print(f"\n{name.upper()}:")
        print("Rows:", len(subset))
        print("Labels:", subset["label"].value_counts().to_dict())
        print("Saved:", path)

    train_hosts = set(train["hostname"])
    val_hosts = set(val["hostname"])
    test_hosts = set(test["hostname"])

    assert train_hosts.isdisjoint(val_hosts)
    assert train_hosts.isdisjoint(test_hosts)
    assert val_hosts.isdisjoint(test_hosts)

    print("\nInvalid URLs skipped:", invalid_urls)
    print("Features:", len(FEATURE_NAMES))
    print("Hostname overlap: NONE")
    print("\nDATA PREPARATION COMPLETED")


if __name__ == "__main__":
    main()
