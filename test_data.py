from pathlib import Path

import pandas as pd

data_path = Path("data/raw/urls/PhiUSIIL_Phishing_URL_Dataset.csv")

if not data_path.exists():
    raise FileNotFoundError(f"File not found: {data_path.resolve()}")

df = pd.read_csv(data_path)

print("Dataset loaded successfully")
print(df.head())
print("Shape:", df.shape)
print("Columns:")
print(df.columns.tolist())
print("\nData types:")
print(df.dtypes)

print("\nMissing values:")
missing_values = df.isnull().sum()
print(missing_values[missing_values > 0])

print("\nDuplicate rows:")
print(df.duplicated().sum())

print("\nLabel distribution:")
print(df["label"].value_counts(dropna=False))

print("\nLabel percentages:")
print(df["label"].value_counts(normalize=True, dropna=False) * 100)
print("\nUnique values in label:")
print(df["label"].unique())

print("\nExample rows for label 0:")
print(df[df["label"] == 0][["URL", "label"]].head())

print("\nExample rows for label 1:")
print(df[df["label"] == 1][["URL", "label"]].head())