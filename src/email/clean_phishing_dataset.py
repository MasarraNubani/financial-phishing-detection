
import pandas as pd
from pathlib import Path

input_path = Path("data/raw/emails/Phishing_Email.csv")
output_path = Path("data/processed/phishing_emails_clean.csv")

df = pd.read_csv(input_path)

print("Original rows:", len(df))

# Keep only the necessary columns
df = df[["Email Text", "Email Type"]].copy()

# Remove missing or empty email texts
df = df.dropna(subset=["Email Text"])
df = df[df["Email Text"].str.strip() != ""].copy()

print("After removing empty emails:", len(df))

# Identify texts with conflicting labels
label_counts = df.groupby("Email Text")["Email Type"].nunique()
conflicting_texts = label_counts[label_counts > 1].index

print("Conflicting texts:", len(conflicting_texts))

# Exclude all conflicting examples
df = df[~df["Email Text"].isin(conflicting_texts)].copy()

# Remove exact duplicates
df = df.drop_duplicates(subset=["Email Text"])

# Convert labels to numeric values
label_mapping = {
    "Safe Email": 0,
    "Phishing Email": 1
}

df["label"] = df["Email Type"].map(label_mapping)

if df["label"].isna().any():
    raise ValueError("Unexpected email labels found.")

df["label"] = df["label"].astype(int)

output_path.parent.mkdir(parents=True, exist_ok=True)

df.to_csv(output_path, index=False, encoding="utf-8-sig")

print("=" * 50)
print("Clean rows:", len(df))
print("Label distribution:")
print(df["label"].value_counts())
print("Saved to:", output_path)

