from pathlib import Path
import pandas as pd


# -------------------------------------------
# 1. Define dataset path
# -------------------------------------------

data_path = Path("data/raw/transactions/creditcard.csv")


# -------------------------------------------
# 2. Load dataset
# -------------------------------------------

df = pd.read_csv(data_path)

print("Dataset loaded successfully.")

print("\nFirst 5 rows:")
print(df.head())

print("\nShape:")
print(df.shape)

print("\nColumns:")
print(df.columns.tolist())

print("\nData Types:")
print(df.dtypes)

print("\nMissing Values:")
print(df.isnull().sum())

print("\nDuplicate Rows:")
print(df.duplicated().sum())


# -------------------------------------------
# 3. Explore target variable
# -------------------------------------------

print("\nClass Distribution:")
print(df["Class"].value_counts())

print("\nClass Percentages:")
print(
    df["Class"]
    .value_counts(normalize=True)
    .mul(100)
)


# -------------------------------------------
# 4. Basic transaction statistics
# -------------------------------------------

print("\nTransaction Amount Statistics:")
print(df["Amount"].describe())

print("\nTransaction Time Statistics:")
print(df["Time"].describe())


# -------------------------------------------
# 5. Compare normal and fraud transactions
# -------------------------------------------

print("\nNormal Transactions Sample:")
print(
    df[df["Class"] == 0][
        ["Time", "Amount", "Class"]
    ].head()
)

print("\nFraud Transactions Sample:")
print(
    df[df["Class"] == 1][
        ["Time", "Amount", "Class"]
    ].head()
)