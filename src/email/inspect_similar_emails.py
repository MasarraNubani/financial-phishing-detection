
from pathlib import Path
import pandas as pd
import joblib
from sklearn.metrics.pairwise import cosine_similarity

BASE_DIR = Path(__file__).resolve().parents[2]

DATA_DIR = BASE_DIR / "data/processed/email_splits"
MODEL_DIR = BASE_DIR / "models"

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

examples = []

for start in range(0, X_test.shape[0], 100):
    end = min(start + 100, X_test.shape[0])

    similarities = cosine_similarity(
        X_test[start:end],
        X_train
    )

    for row_idx in range(similarities.shape[0]):
        scores = similarities[row_idx]
        best_train_idx = scores.argmax()
        score = float(scores[best_train_idx])

        if score >= 0.99:
            test_idx = start + row_idx

            examples.append({
                "similarity": min(score, 1.0),
                "test_label": int(test_df.iloc[test_idx]["label"]),
                "train_label": int(train_df.iloc[best_train_idx]["label"]),
                "test_text": str(
                    test_df.iloc[test_idx]["Email Text"]
                )[:350],
                "train_text": str(
                    train_df.iloc[best_train_idx]["Email Text"]
                )[:350],
            })

examples.sort(
    key=lambda item: item["similarity"],
    reverse=True
)

print("=" * 50)
print("HIGHLY SIMILAR EMAIL EXAMPLES")
print("=" * 50)
print("Total pairs found:", len(examples))

for i, example in enumerate(examples[:5], start=1):
    print(f"\nEXAMPLE {i}")
    print("Similarity:", round(example["similarity"], 5))
    print("Test label:", example["test_label"])
    print("Train label:", example["train_label"])
    print("TEST TEXT:", repr(example["test_text"]))
    print("TRAIN TEXT:", repr(example["train_text"]))
    print("-" * 50)
