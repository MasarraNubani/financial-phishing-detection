from pathlib import Path

import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_score,
    recall_score,
    f1_score
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler


# Read dataset
data_path = Path("data/raw/urls/PhiUSIIL_Phishing_URL_Dataset.csv")

if not data_path.exists():
    raise FileNotFoundError(f"Dataset not found: {data_path.resolve()}")

df = pd.read_csv(data_path)

# Remove text columns
columns_to_drop = [
    "FILENAME",
    "URL",
    "Domain",
    "TLD",
    "Title"
]

df = df.drop(columns=columns_to_drop)

# Separate features and target
X = df.drop(columns=["label"])
y = df["label"]

# Split dataset
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y
)

# Scale features
scaler = StandardScaler()

X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)

# Create baseline model
model = LogisticRegression(
    max_iter=1000,
    random_state=42
)

# Train model
print("Training Logistic Regression model...")

model.fit(X_train_scaled, y_train)

print("Training completed.")

# Predictions
y_pred = model.predict(X_test_scaled)

# Evaluation
accuracy = accuracy_score(y_test, y_pred)

print("\nAccuracy:", accuracy)

print("\nConfusion Matrix:")
print(confusion_matrix(y_test, y_pred))

print("\nClassification Report:")
print(classification_report(
    y_test,
    y_pred,
    target_names=["Phishing", "Legitimate"]
))

print("Precision:", precision_score(y_test, y_pred))
print("Recall:", recall_score(y_test, y_pred))
print("F1 Score:", f1_score(y_test, y_pred))
print("\nPhishing Precision:",
      precision_score(y_test, y_pred, pos_label=0))

print("Phishing Recall:",
      recall_score(y_test, y_pred, pos_label=0))

print("Phishing F1 Score:",
      f1_score(y_test, y_pred, pos_label=0))