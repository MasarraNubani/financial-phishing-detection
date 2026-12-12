from pathlib import Path
import pandas as pd


# --------------------------------------------------
# 1. Paths
# --------------------------------------------------

input_path = Path(
    "data/raw/transactions/creditcard.csv"
)

output_folder = Path(
    "data/processed"
)

output_folder.mkdir(
    parents=True,
    exist_ok=True,
)

output_path = (
    output_folder
    / "transactions_clean.csv"
)


# --------------------------------------------------
# 2. Load dataset
# --------------------------------------------------

print("Loading transaction dataset...")

df = pd.read_csv(input_path)

print("Dataset loaded successfully.")

print("\nOriginal shape:")
print(df.shape)


# --------------------------------------------------
# 3. Check duplicate distribution
# --------------------------------------------------

duplicate_mask = df.duplicated(
    keep=False
)

duplicate_rows = df[
    duplicate_mask
]

print("\nTotal rows involved in duplicate groups:")
print(len(duplicate_rows))

print("\nDuplicate rows by class:")
print(
    duplicate_rows[
        "Class"
    ].value_counts()
)


# --------------------------------------------------
# 4. Remove exact duplicate rows
#
# This prevents identical records from potentially
# appearing in both training and testing datasets.
# --------------------------------------------------

before = len(df)

df = (
    df
    .drop_duplicates()
    .reset_index(drop=True)
)

after = len(df)

print("\nRemoved duplicate rows:")
print(before - after)

print("\nShape after duplicate removal:")
print(df.shape)


# --------------------------------------------------
# 5. Check missing values
# --------------------------------------------------

missing_values = (
    df.isnull().sum().sum()
)

print("\nTotal missing values:")
print(missing_values)


# --------------------------------------------------
# 6. Validate target
# --------------------------------------------------

print("\nClass distribution after cleaning:")

print(
    df["Class"]
    .value_counts()
)

print("\nClass percentages after cleaning:")

print(
    df["Class"]
    .value_counts(
        normalize=True
    )
    .mul(100)
)


# --------------------------------------------------
# 7. Check feature types
# --------------------------------------------------

print("\nData types:")

print(df.dtypes)


# --------------------------------------------------
# 8. Save cleaned dataset
# --------------------------------------------------

df.to_csv(
    output_path,
    index=False,
)

print("\nCleaned transaction dataset saved in:")
print(output_path)