
from pathlib import Path
import numpy as np
import pandas as pd
import joblib
from sklearn.neighbors import NearestNeighbors

BASE_DIR = Path(__file__).resolve().parents[2]

INPUT_FILE = BASE_DIR / "data/processed/phishing_emails_clean.csv"
OUTPUT_FILE = BASE_DIR / "data/processed/phishing_emails_grouped.csv"
VECTORIZER_FILE = BASE_DIR / "models/email_tfidf_vectorizer.joblib"

df = pd.read_csv(INPUT_FILE)

vectorizer = joblib.load(VECTORIZER_FILE)
X = vectorizer.transform(df["Email Text"].fillna("").astype(str))

# Union-Find: connect near-duplicate emails into groups
parent = np.arange(len(df))
size = np.ones(len(df), dtype=int)

def find(x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x

def union(a, b):
    ra, rb = find(a), find(b)

    if ra == rb:
        return

    if size[ra] < size[rb]:
        ra, rb = rb, ra

    parent[rb] = ra
    size[ra] += size[rb]

neighbors = NearestNeighbors(
    radius=0.05,
    metric="cosine",
    algorithm="brute",
    n_jobs=4
)

neighbors.fit(X)

print("Building near-duplicate groups...")

batch_size = 100

for start in range(0, X.shape[0], batch_size):
    end = min(start + batch_size, X.shape[0])

    indices = neighbors.radius_neighbors(
        X[start:end],
        return_distance=False
    )

    for offset, neighbor_ids in enumerate(indices):
        i = start + offset

        for j in neighbor_ids:
            j = int(j)

            if i != j:
                union(i, j)

roots = [find(i) for i in range(len(df))]
df["group_id"] = pd.factorize(np.array(roots))[0]
group_sizes = df.groupby("group_id").size()

mixed_groups = (
    df.groupby("group_id")["label"].nunique() > 1
).sum()

OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
df.to_csv(OUTPUT_FILE, index=False)

print("=" * 50)
print("EMAIL GROUPING RESULTS")
print("=" * 50)
print("Total emails:", len(df))
print("Total groups:", df["group_id"].nunique())
print("Groups with multiple emails:", (group_sizes > 1).sum())
print("Largest group size:", group_sizes.max())
print("Groups with conflicting labels:", mixed_groups)
print("Saved to:", OUTPUT_FILE)
print("=" * 50)
