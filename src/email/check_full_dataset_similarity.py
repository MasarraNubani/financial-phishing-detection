
from pathlib import Path
import pandas as pd
import joblib
import numpy as np
from sklearn.neighbors import NearestNeighbors

BASE_DIR = Path(__file__).resolve().parents[2]

DATA_FILE = BASE_DIR / "data/processed/phishing_emails_clean.csv"
VECTORIZER_FILE = BASE_DIR / "models/email_tfidf_vectorizer.joblib"

df = pd.read_csv(DATA_FILE)
vectorizer = joblib.load(VECTORIZER_FILE)

X = vectorizer.transform(
    df["Email Text"].fillna("").astype(str)
)

print("Searching for near-duplicate emails...")

# Cosine distance <= 0.05 means similarity >= 0.95
neighbors = NearestNeighbors(
    radius=0.05,
    metric="cosine",
    algorithm="brute",
    n_jobs=4
)

neighbors.fit(X)

batch_size = 100
pairs = set()

for start in range(0, X.shape[0], batch_size):
    end = min(start + batch_size, X.shape[0])

    distances, indices = neighbors.radius_neighbors(
        X[start:end],
        return_distance=True,
        sort_results=False
    )

    for offset, neighbor_ids in enumerate(indices):
        i = start + offset

        for j in neighbor_ids:
            j = int(j)
            if i < j:
                pairs.add((i, j))

print("=" * 50)
print("FULL DATASET SIMILARITY")
print("=" * 50)
print("Total emails:", len(df))
print("Near-duplicate pairs (>= 0.95):", len(pairs))

involved = set()

for i, j in pairs:
    involved.add(i)
    involved.add(j)

print("Emails involved in near-duplicates:", len(involved))

conflicting_pairs = sum(
    df.iloc[i]["label"] != df.iloc[j]["label"]
    for i, j in pairs
)

print("Pairs with different labels:", conflicting_pairs)
print("=" * 50)
