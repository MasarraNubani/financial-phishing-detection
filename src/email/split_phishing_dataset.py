
import pandas as pd
from pathlib import Path
from sklearn.model_selection import train_test_split

INPUT_FILE = Path("data/processed/phishing_emails_clean.csv")
OUTPUT_DIR = Path("data/processed/email_splits")

df = pd.read_csv(INPUT_FILE)

# First split: 70% training, 30% temporary
train_df, temp_df = train_test_split(
    df,
    test_size=0.30,
    random_state=42,
    stratify=df["label"]
)

# Second split: 15% validation, 15% testing
val_df, test_df = train_test_split(
    temp_df,
    test_size=0.50,
    random_state=42,
    stratify=temp_df["label"]
)

# Check for exact text overlap
train_texts = set(train_df["Email Text"])
val_texts = set(val_df["Email Text"])
test_texts = set(test_df["Email Text"])

assert not (train_texts & val_texts)
assert not (train_texts & test_texts)
assert not (val_texts & test_texts)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

train_df.to_csv(OUTPUT_DIR / "train.csv", index=False)
val_df.to_csv(OUTPUT_DIR / "validation.csv", index=False)
test_df.to_csv(OUTPUT_DIR / "test.csv", index=False)

print("=" * 50)
print("Training:", len(train_df))
print("Validation:", len(val_df))
print("Testing:", len(test_df))
print("Total:", len(df))
print("=" * 50)

print("Training labels:")
print(train_df["label"].value_counts())

print("Validation labels:")
print(val_df["label"].value_counts())

print("Testing labels:")
print(test_df["label"].value_counts())

print("=" * 50)
print("Exact text overlap: NONE")
print("Saved to:", OUTPUT_DIR)
