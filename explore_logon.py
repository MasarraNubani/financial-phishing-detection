from pathlib import Path
import pandas as pd

data_path = Path("data/raw/logins/logon.csv")

df = pd.read_csv(data_path)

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

print("\nActivity Counts:")
print(df["activity"].value_counts())

print("\nUnique Users:")
print(df["user"].nunique())

print("\nUnique PCs:")
print(df["pc"].nunique())