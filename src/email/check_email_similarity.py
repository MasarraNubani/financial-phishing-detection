
from pathlib import Path
import pandas as pd
import joblib
from sklearn.metrics.pairwise import cosine_similarity

BASE_DIR = Path(__file__).resolve().parents[2]

# New group-based dataset splits
DATA_DIR = BASE_DIR / "data/processed/email_grouped_splits"

# New trained model directory
MODEL_DIR = BASE_DIR / "models/email_grouped"

train_df = pd.read_csv(DATA_DIR / "train.csv")
test_df = pd.read_csv(DATA_DIR / "test.csv")

vectorizer = joblib.load(
    MODEL_DIR / "email_tfidf_vectorizer.joblib"
)

X_train = vectorizer.transform(
    train_df["Email Text"].fillna("").astype(str)
)

X_test = vectorizer.transform(
    test_df["Email Text"].fillna("").astype(str)
)

print("Checking similarity...")

# Process in batches to avoid high memory usage
batch_size = 100
max_similarities = []

for start in range(0, X_test.shape[0], batch_size):
    end = min(start + batch_size, X_test.shape[0])

    similarities = cosine_similarity(
        X_test[start:end],
        X_train
    )

    max_similarities.extend(
        similarities.max(axis=1)
    )

results = pd.DataFrame({
    "max_similarity": max_similarities
})

print("=" * 50)
print("EMAIL SIMILARITY RESULTS")
print("=" * 50)

print("Training emails:", len(train_df))
print("Testing emails:", len(test_df))

for threshold in [0.90, 0.95, 0.99]:
    count = (results["max_similarity"] >= threshold).sum()
    print(f"Similarity >= {threshold}: {count}")

print(
    "Maximum similarity:",
    min(float(results["max_similarity"].max()), 1.0)
)

print(
    "Average similarity:",
    results["max_similarity"].mean()
)

print("=" * 50)
