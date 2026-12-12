from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

# Read dataset
data_path = Path(
    "data/raw/urls/PhiUSIIL_Phishing_URL_Dataset.csv"
)

df = pd.read_csv(data_path)

print("Original Shape:", df.shape)

# Remove text columns
columns_to_drop = [
    "FILENAME",
    "URL",
    "Domain",
    "TLD",
    "Title"
]

df = df.drop(columns=columns_to_drop)

print("Shape After Dropping:", df.shape)
print(df.head())

# Separate features and target
X = df.drop(columns=["label"])
y = df["label"]

print("\nFeatures Shape:", X.shape)
print("Target Shape:", y.shape)

# Split into training and testing sets
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y
)

print("\nTraining Features Shape:", X_train.shape)
print("Testing Features Shape:", X_test.shape)

print("Training Labels Shape:", y_train.shape)
print("Testing Labels Shape:", y_test.shape)

print("\nTraining label distribution:")
print(y_train.value_counts(normalize=True))

print("\nTesting label distribution:")
print(y_test.value_counts(normalize=True))