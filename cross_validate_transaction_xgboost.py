from pathlib import Path

import pandas as pd
from xgboost import XGBClassifier

from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold


# --------------------------------------------------
# 1. Paths
# --------------------------------------------------

data_path = Path(
    "data/processed/transactions_clean.csv"
)

reports_folder = Path("reports")

reports_folder.mkdir(
    parents=True,
    exist_ok=True,
)


# --------------------------------------------------
# 2. Load dataset
# --------------------------------------------------

if not data_path.exists():
    raise FileNotFoundError(
        f"Dataset not found: {data_path.resolve()}"
    )

print("Loading cleaned transaction dataset...")

df = pd.read_csv(data_path)

print("Dataset loaded successfully.")
print("Shape:", df.shape)


# --------------------------------------------------
# 3. Features and target
# --------------------------------------------------

X = df.drop(
    columns=["Class"]
)

y = df["Class"]

print("\nFeatures shape:")
print(X.shape)

print("\nTarget shape:")
print(y.shape)

print("\nClass distribution:")
print(y.value_counts())


# --------------------------------------------------
# 4. Stratified 5-Fold Cross Validation
# --------------------------------------------------

skf = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)


# --------------------------------------------------
# 5. Store fold results
# --------------------------------------------------

fold_results = []

fold_number = 1


# --------------------------------------------------
# 6. Cross Validation Loop
# --------------------------------------------------

for train_index, test_index in skf.split(X, y):

    print("\n================================")
    print(f"Fold {fold_number}")
    print("================================")

    X_train = X.iloc[train_index]
    X_test = X.iloc[test_index]

    y_train = y.iloc[train_index]
    y_test = y.iloc[test_index]


    # ----------------------------------------------
    # Calculate class imbalance weight
    # using training data only
    # ----------------------------------------------

    negative_samples = int(
        (y_train == 0).sum()
    )

    positive_samples = int(
        (y_train == 1).sum()
    )

    scale_pos_weight = (
        negative_samples
        / positive_samples
    )

    print(
        "Negative training samples:",
        negative_samples,
    )

    print(
        "Positive training samples:",
        positive_samples,
    )

    print(
        "scale_pos_weight:",
        scale_pos_weight,
    )


    # ----------------------------------------------
    # Build model
    # ----------------------------------------------

    model = XGBClassifier(
        n_estimators=300,
        max_depth=6,
        learning_rate=0.05,
        subsample=0.80,
        colsample_bytree=0.80,
        objective="binary:logistic",
        eval_metric="logloss",
        scale_pos_weight=scale_pos_weight,
        random_state=42,
        n_jobs=-1,
    )


    # ----------------------------------------------
    # Train
    # ----------------------------------------------

    print(
        f"Training Fold {fold_number}..."
    )

    model.fit(
        X_train,
        y_train,
    )


    # ----------------------------------------------
    # Predictions
    # ----------------------------------------------

    y_pred = model.predict(
        X_test
    )

    y_probability = (
        model.predict_proba(
            X_test
        )[:, 1]
    )


    # ----------------------------------------------
    # Evaluation
    # ----------------------------------------------

    accuracy = accuracy_score(
        y_test,
        y_pred,
    )

    precision = precision_score(
        y_test,
        y_pred,
        zero_division=0,
    )

    recall = recall_score(
        y_test,
        y_pred,
        zero_division=0,
    )

    f1 = f1_score(
        y_test,
        y_pred,
        zero_division=0,
    )

    roc_auc = roc_auc_score(
        y_test,
        y_probability,
    )

    pr_auc = average_precision_score(
        y_test,
        y_probability,
    )


    # ----------------------------------------------
    # Print Fold Results
    # ----------------------------------------------

    print(
        f"\nFold {fold_number} Results:"
    )

    print(
        "Accuracy:",
        accuracy,
    )

    print(
        "Fraud Precision:",
        precision,
    )

    print(
        "Fraud Recall:",
        recall,
    )

    print(
        "Fraud F1:",
        f1,
    )

    print(
        "ROC-AUC:",
        roc_auc,
    )

    print(
        "PR-AUC:",
        pr_auc,
    )


    # ----------------------------------------------
    # Store results
    # ----------------------------------------------

    fold_results.append(
        {
            "fold": fold_number,
            "accuracy": accuracy,
            "fraud_precision": precision,
            "fraud_recall": recall,
            "fraud_f1": f1,
            "roc_auc": roc_auc,
            "pr_auc": pr_auc,
            "scale_pos_weight": (
                scale_pos_weight
            ),
        }
    )

    fold_number += 1


# --------------------------------------------------
# 7. Convert results to DataFrame
# --------------------------------------------------

results_df = pd.DataFrame(
    fold_results
)


# --------------------------------------------------
# 8. Mean results
# --------------------------------------------------

mean_results = {
    "fold": "Mean",
    "accuracy": (
        results_df[
            "accuracy"
        ].mean()
    ),
    "fraud_precision": (
        results_df[
            "fraud_precision"
        ].mean()
    ),
    "fraud_recall": (
        results_df[
            "fraud_recall"
        ].mean()
    ),
    "fraud_f1": (
        results_df[
            "fraud_f1"
        ].mean()
    ),
    "roc_auc": (
        results_df[
            "roc_auc"
        ].mean()
    ),
    "pr_auc": (
        results_df[
            "pr_auc"
        ].mean()
    ),
    "scale_pos_weight": (
        results_df[
            "scale_pos_weight"
        ].mean()
    ),
}


# --------------------------------------------------
# 9. Standard deviation results
# --------------------------------------------------

std_results = {
    "fold": "Std",
    "accuracy": (
        results_df[
            "accuracy"
        ].std()
    ),
    "fraud_precision": (
        results_df[
            "fraud_precision"
        ].std()
    ),
    "fraud_recall": (
        results_df[
            "fraud_recall"
        ].std()
    ),
    "fraud_f1": (
        results_df[
            "fraud_f1"
        ].std()
    ),
    "roc_auc": (
        results_df[
            "roc_auc"
        ].std()
    ),
    "pr_auc": (
        results_df[
            "pr_auc"
        ].std()
    ),
    "scale_pos_weight": (
        results_df[
            "scale_pos_weight"
        ].std()
    ),
}


# --------------------------------------------------
# 10. Add summary rows
# --------------------------------------------------

summary_df = pd.DataFrame(
    [
        mean_results,
        std_results,
    ]
)

final_results = pd.concat(
    [
        results_df,
        summary_df,
    ],
    ignore_index=True,
)


# --------------------------------------------------
# 11. Print final summary
# --------------------------------------------------

print("\n================================")
print("5-Fold Cross Validation Summary")
print("================================")

print(
    final_results
)


print("\nMean Results:")

print(
    "Accuracy:",
    mean_results["accuracy"],
)

print(
    "Fraud Precision:",
    mean_results[
        "fraud_precision"
    ],
)

print(
    "Fraud Recall:",
    mean_results[
        "fraud_recall"
    ],
)

print(
    "Fraud F1:",
    mean_results[
        "fraud_f1"
    ],
)

print(
    "ROC-AUC:",
    mean_results[
        "roc_auc"
    ],
)

print(
    "PR-AUC:",
    mean_results[
        "pr_auc"
    ],
)


print("\nStandard Deviations:")

print(
    "Accuracy STD:",
    std_results["accuracy"],
)

print(
    "Precision STD:",
    std_results[
        "fraud_precision"
    ],
)

print(
    "Recall STD:",
    std_results[
        "fraud_recall"
    ],
)

print(
    "F1 STD:",
    std_results[
        "fraud_f1"
    ],
)

print(
    "ROC-AUC STD:",
    std_results[
        "roc_auc"
    ],
)

print(
    "PR-AUC STD:",
    std_results[
        "pr_auc"
    ],
)


# --------------------------------------------------
# 12. Save report
# --------------------------------------------------

report_path = (
    reports_folder
    / "transaction_xgboost_cross_validation.csv"
)

final_results.to_csv(
    report_path,
    index=False,
)

print("\nCross-validation report saved in:")
print(report_path)