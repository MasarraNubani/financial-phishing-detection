
from pathlib import Path
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

BASE_DIR = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    BASE_DIR / "data/processed/phishing_emails_grouped.csv"
)

OUTPUT_DIR = (
    BASE_DIR / "data/processed/email_grouped_splits"
)

df = pd.read_csv(INPUT_FILE)

# First split: approximately 70% train, 30% temporary
splitter1 = StratifiedGroupKFold(
    n_splits=10,
    shuffle=True,
    random_state=42
)

folds1 = list(
    splitter1.split(
        df,
        y=df["label"],
        groups=df["group_id"]
    )
)

# Select three folds closest to 30% of total rows
target_temp_size = 0.30 * len(df)

best_selection = None
best_difference = float("inf")

from itertools import combinations

for selected in combinations(range(10), 3):
    temp_indices = sorted(
        set().union(
            *(set(folds1[i][1]) for i in selected)
        )
    )

    difference = abs(len(temp_indices) - target_temp_size)

    if difference < best_difference:
        best_difference = difference
        best_selection = temp_indices

temp_df = df.iloc[best_selection].copy()
train_df = df.drop(df.index[best_selection]).copy()

# Second split: approximately 15% validation, 15% test
splitter2 = StratifiedGroupKFold(
    n_splits=2,
    shuffle=True,
    random_state=43
)

val_idx, test_idx = next(
    splitter2.split(
        temp_df,
        y=temp_df["label"],
        groups=temp_df["group_id"]
    )
)

val_df = temp_df.iloc[val_idx].copy()
test_df = temp_df.iloc[test_idx].copy()

# Verify groups do not overlap
train_groups = set(train_df["group_id"])
val_groups = set(val_df["group_id"])
test_groups = set(test_df["group_id"])

assert not train_groups.intersection(val_groups)
assert not train_groups.intersection(test_groups)
assert not val_groups.intersection(test_groups)

assert len(train_df) + len(val_df) + len(test_df) == len(df)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

train_df.to_csv(OUTPUT_DIR / "train.csv", index=False)
val_df.to_csv(OUTPUT_DIR / "validation.csv", index=False)
test_df.to_csv(OUTPUT_DIR / "test.csv", index=False)

print("=" * 50)
print("GROUP-BASED SPLIT RESULTS")
print("=" * 50)

for name, part in [
    ("Training", train_df),
    ("Validation", val_df),
    ("Testing", test_df)
]:
    print(f"\n{name}: {len(part)} emails")
    print("Percentage:", round(len(part) / len(df) * 100, 2))
    print("Labels:")
    print(part["label"].value_counts())

print("\nGroup overlap: NONE")
print("Saved to:", OUTPUT_DIR)
print("=" * 50)
