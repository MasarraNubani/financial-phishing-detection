# Machine Learning Datasets, Methodology, and Evaluation Report

## 1. Purpose and scope

This report documents the implemented machine learning portion of the Financial Phishing Detection project. It describes the datasets, data cleaning, split strategies, feature engineering, classifiers, imbalance handling, threshold selection, evaluation protocol, deployment interfaces, and known methodological limitations.

The report is based on the repository artifacts and on evaluation experiments executed with the deployed models. It covers four binary detection tasks:

1. Email phishing detection.
2. Malicious URL detection.
3. Suspicious login detection.
4. Fraudulent transaction detection.

Event correlation, incident lifecycle management, alerting, and LLM reasoning consume the model outputs, but they are separate evaluation problems. Their performance must not be inferred from the classifier metrics in this report.

The report also documents the Gmail Inbox connector and its live verification with the existing email and URL classifiers.

Section 5.4 documents the deployed URL classifier and its cross-source evaluation. The earlier PhiUSIIL results are retained as historical benchmarks.

## 2. Implemented ML architecture

```mermaid
flowchart LR
    Gmail[Gmail Inbox] --> OAuth[Read-only Gmail API]
    OAuth --> MIME[MIME text and link extraction]
    MIME --> A
    A[Raw source event] --> B[Validation and preprocessing]
    B --> C[Task-specific feature extraction]
    C --> D[XGBoost binary classifier]
    D --> E[Positive-class score]
    E --> F[Validated decision threshold]
    F --> G[Task classification]
    G --> H[Unified security event]
    H --> J[Gmail CLI JSON output]
    H --> I[Persistent event and correlation pipeline]
```

The deployed email, URL, login, and transaction detectors use `XGBClassifier` with the `binary:logistic` objective. Each detector has a different feature representation, class distribution, split strategy, threshold, and operational interpretation.

The active prediction modules are:

| Task | Prediction module | Deployed artifact | Positive output |
|---|---|---|---|
| Email | [`src/email/predict_email.py`](../src/email/predict_email.py) | `models/email_grouped/email_xgboost_model.joblib` | `PHISHING` |
| URL | [`src/url/predict_url.py`](../src/url/predict_url.py) | `models/url_only/url_only_xgboost.joblib` | `PHISHING` |
| Login | [`src/login/predict_login.py`](../src/login/predict_login.py) | `models/logon_v2/logon_xgboost.joblib` | `SUSPICIOUS` |
| Transaction | [`src/transaction/predict_transaction.py`](../src/transaction/predict_transaction.py) | `models/transaction_comparison/transaction_unweighted.joblib` | `SUSPICIOUS` |

The models perform supervised binary classification. The login detector is sometimes described as anomaly detection because it uses behavioral features. Its implemented algorithm is still a supervised XGBoost classifier trained on rule-derived labels. The event correlation engine is deterministic and rule-based, not a fifth machine learning classifier.

## 3. Dataset inventory

### 3.1 Dataset summary

| Task | Repository dataset | Raw rows | Clean or modeled rows | Target |
|---|---|---:|---:|---|
| Email | `data/raw/emails/Phishing_Email.csv` | 18,650 | 17,535 | `label`, where 1 is phishing |
| URL | `data/raw/urls/PhiUSIIL_Phishing_URL_Dataset.csv` | 235,795 | 235,370 split rows | Source `label` is converted so 1 is phishing for modeling |
| Login | `data/raw/logins/logon.csv` from CERT/ExactData R1 | 849,579 events | 470,869 modeled logon rows | `label`, where 1 is rule-labeled suspicious |
| Transaction | `data/raw/transactions/creditcard.csv` | 284,807 | 283,726 | `Class`, where 1 is fraud |

The repository contains the local data files, but it does not contain a central dataset provenance document with download URLs, versions, checksums, and access dates for every dataset. Those bibliographic fields should be added before final academic submission. The CERT R1 directory includes an ExactData license that permits reports and research papers subject to its terms. Raw licensed records should not be reproduced in the report.

### 3.2 Dataset provenance and suitability

The available artifacts support a task-based rationale for dataset suitability. The repository does not record a historical search or ranking of all datasets considered.

| Task | Provenance and basis for suitability |
|---|---|
| Email | The local CSV contains message text and binary phishing labels. Exact class counts match the corpus independently examined by a published leakage study. The local download and version history remain undocumented. Labeled text supports supervised classification and the same text representation can be produced from Gmail. The available labels cover general phishing, so financial-sector performance requires a separate labeled evaluation. [Published corpus analysis](https://www.mdpi.com/1999-5903/18/12/653) |
| URL | The official PhiUSIIL benchmark contains labeled URL strings. The project derives its own 15 features that the live scanner can compute directly from those strings. The original publication describes a broader method that includes similarity and incremental learning. [Original PhiUSIIL publication](https://doi.org/10.1016/j.cose.2023.103545) · [UCI dataset](https://archive.ics.uci.edu/dataset/967/phiusiil%2Bphishing%2Burl%2Bdataset) |
| Login | CERT/ExactData provides synthetic activity sequences with timestamps, users, devices, and logon/logoff types. These fields support historical features comparable to those available from the Windows collector. The project generates its own suspiciousness labels, so the results characterize agreement with those rules. [CERT dataset documentation](https://www.sei.cmu.edu/library/insider-threat-test-dataset/) |
| Transaction | The local CSV matches the published ULB benchmark schema and raw class counts. Its fraud labels, timestamps, and rare positive class support temporal evaluation. The anonymized fields and absence of account identifiers limit use with live transaction records and account histories. The original local download is undocumented. [ULB dataset release](https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud) |

### 3.3 Final split distributions

The counts below were read from the actual processed split files. “Positive” means the security-relevant class used by each deployed classifier.

| Task | Split | Negative | Positive | Positive rate | Imbalance ratio |
|---|---|---:|---:|---:|---:|
| Email | Train | 7,685 | 4,589 | 37.388% | 1.67:1 |
| Email | Validation | 1,647 | 984 | 37.400% | 1.67:1 |
| Email | Test | 1,647 | 983 | 37.376% | 1.68:1 |
| URL | Train | 94,287 | 70,342 | 42.728% | 1.34:1 |
| URL | Validation | 20,293 | 14,736 | 42.068% | 1.38:1 |
| URL | Test | 20,270 | 15,442 | 43.240% | 1.31:1 |
| Login | Train | 320,718 | 24,788 | 7.174% | 12.94:1 |
| Login | Validation | 51,032 | 4,010 | 7.285% | 12.73:1 |
| Login | Test | 65,361 | 4,960 | 7.053% | 13.18:1 |
| Transaction | Train | 198,243 | 366 | 0.184% | 541.65:1 |
| Transaction | Validation | 42,505 | 55 | 0.129% | 772.82:1 |
| Transaction | Test | 42,505 | 52 | 0.122% | 817.40:1 |

The exact machine-readable distributions are stored in [`reports/model_evaluation/class_distributions.csv`](../reports/model_evaluation/class_distributions.csv).

## 4. Email phishing classifier

### 4.1 Data and labels

The raw file contains 18,650 rows:

- 11,322 `Safe Email` rows.
- 7,328 `Phishing Email` rows.
- 16 missing values across the raw table.

[`src/email/clean_phishing_dataset.py`](../src/email/clean_phishing_dataset.py) performs the following operations:

1. Retains `Email Text` and `Email Type`.
2. Removes missing and empty message text.
3. identifies identical texts that have conflicting labels and removes all such conflicting examples.
4. Removes exact duplicate message text.
5. Maps `Safe Email` to 0 and `Phishing Email` to 1.

The cleaned dataset contains 17,535 unique labeled messages, including 10,979 safe and 6,556 phishing messages. No missing values remain in the cleaned file.

### 4.2 Near-duplicate grouping and split

Exact duplicate removal alone does not prevent highly similar templates from appearing in training and testing. [`src/email/create_email_groups.py`](../src/email/create_email_groups.py) represents messages with TF-IDF and joins examples whose cosine distance is within `0.05` into connected groups. [`src/email/split_grouped_emails.py`](../src/email/split_grouped_emails.py) then uses `StratifiedGroupKFold` with seeds 42 and 43 to produce approximately 70% training, 15% validation, and 15% testing while keeping each `group_id` in only one split.

This approach reduces template leakage and approximately preserves the class ratio. One reproducibility concern remains. The grouping script loads `models/email_tfidf_vectorizer.joblib`, an earlier vectorizer artifact. The repository does not record the exact data used to fit that grouping vectorizer. The final classifier vectorizer is correctly fitted only on its training split, but the grouping artifact provenance must be documented or regenerated through a single reproducible pipeline.

### 4.3 Feature extraction

[`src/email/train_email_xgboost.py`](../src/email/train_email_xgboost.py) fits a `TfidfVectorizer` only on training text and transforms validation text with the fitted object. Its configuration is:

- Maximum 15,000 features.
- Word unigrams and bigrams using `ngram_range=(1, 2)`.
- `min_df=2` to exclude terms occurring in fewer than two training messages.
- `max_df=0.95` to remove terms appearing in more than 95% of training messages.
- Sublinear term frequency.
- `float32` sparse output.

TF-IDF gives higher values to terms that are frequent within a message but less common across the training corpus. Sparse text features are passed directly to XGBoost. No numeric scaling or categorical encoding is applied.

### 4.4 Classifier and balancing

The deployed XGBoost email model uses:

| Parameter | Value |
|---|---:|
| `n_estimators` | 250 |
| `max_depth` | 5 |
| `learning_rate` | 0.08 |
| `subsample` | 0.8 |
| `colsample_bytree` | 0.8 |
| `objective` | `binary:logistic` |
| `eval_metric` | `logloss` |
| `tree_method` | `hist` |
| `random_state` | 42 |

The deployed XGBoost email model is unweighted. Its training imbalance is 1.67:1, and the unweighted XGBoost candidate achieved slightly higher validation F1 than weighted XGBoost. The deployed cutoff was `0.4909554421901703`.

### 4.5 Deployed email model

The deployed email classifier is the unweighted XGBoost model with the training-fitted TF-IDF vectorizer. It uses the original validation-selected threshold of `0.4909554421901703`. On the grouped test split of 2,630 messages, it detected 940 of 983 phishing messages, missed 43, and flagged 51 of 1,647 benign messages. Precision was 94.85%, recall was 95.63%, and F1 was 95.24%. The Gmail monitor uses this artifact for new scans. Performance on independently labeled live Gmail traffic remains unmeasured.

## 5. URL phishing classifier

### 5.1 Data preparation and split

The raw PhiUSIIL file contains 235,795 rows with no missing values:

- Source label 1 has 134,850 rows.
- Source label 0 has 100,945 rows.

The source encoding is important. In this dataset, source label 0 is treated as phishing and source label 1 as legitimate. The training and evaluation code converts the target so that deployed positive class 1 means phishing.

[`src/url/prepare_url_only_data.py`](../src/url/prepare_url_only_data.py) reads only `URL` and `label`, removes exact duplicate URLs, rejects invalid URLs through the production feature extractor, and creates a lowercase hostname group. `GroupShuffleSplit` with seed 42 creates a 70% training split and divides the remaining 30% equally between validation and testing. Hostnames are asserted to be disjoint across all splits.

The group split is stronger than a random row split because identical hostnames cannot cross partitions. It does not group registrable domains, campaigns, or related subdomains, so some campaign-level similarity may remain.

### 5.2 Features

[`src/url/url_feature_extractor.py`](../src/url/url_feature_extractor.py) validates that a URL has an HTTP or HTTPS scheme and a hostname, then generates 15 lexical and structural features:

1. URL length.
2. Domain length.
3. Whether the hostname is an IP address.
4. Top-level-domain length.
5. Number of subdomains.
6. Number of letters.
7. Letter ratio.
8. Number of digits.
9. Digit ratio.
10. Number of equals signs.
11. Number of question marks.
12. Number of ampersands.
13. Number of non-alphanumeric characters.
14. Special-character ratio.
15. Whether the scheme is HTTPS.

The same feature function is imported by training preparation and production inference, which reduces training-serving skew. No DNS lookup, page download, reputation service, or live URL visit is performed.

### 5.3 Classifier and balancing

| Parameter | Value |
|---|---:|
| `n_estimators` | 700 maximum |
| `best_iteration` | 482 |
| `max_depth` | 5 |
| `learning_rate` | 0.05 |
| `subsample` | 0.85 |
| `colsample_bytree` | 0.9 |
| `eval_metric` | `aucpr` |
| `early_stopping_rounds` | 35 |
| `random_state` | 42 |

The training distribution is close enough to balanced that the deployed model uses no class weighting or resampling. Weighted and unweighted models were compared on the same validation protocol. The unweighted candidate achieved marginally higher validation F1 and was selected. The deployed threshold is `0.7365750074386597`.

### 5.4 Deployed URL classifier and cross-source evaluation

The original PhiUSIIL classifier performed strongly on its own hostname-held-out split, but flagged 296 of 300 benign URLs in a later PhreshPhish test at its deployed cutoff. Gmail review also showed clusters of high scores on ordinary-looking documentation, newsletter, and redirect URLs. This motivated retraining on a different source and evaluating by registrable domain. A URL model score is a ranking signal and was not validated as a calibrated probability of phishing.

Two datasets served different purposes.

| Dataset | Preparation and role | Class counts |
| --- | --- | --- |
| Project URL expansion pilot | Benign URLs from official documentation indexes including Python, pandas, MDN and NGINX, and phishing entries from the OpenPhish Community Feed. The build excluded conflicting or overlapping examples and reserved registrable domains across splits. Used to investigate cross-source generalization and weighting. | Development 713 benign and 209 phishing. Holdout 192 benign and 66 phishing. Development was split into training (563 and 157) and validation (150 and 52). |
| PhreshPhish modeling experiment | Labeled metadata from the PhreshPhish corpus. The experiment sampled one URL per registrable domain, excluded overlaps with earlier data as recorded in the experiment report, and used disjoint domains across splits. | Training 900 benign and 900 phishing. Validation 300 and 300. Initial test 300 and 300. |
| PhreshPhish follow-up | A separate metadata block (indices 24,000–29,999), sampled to 600 examples with domains excluded from earlier tuning splits and samples according to the follow-up record. Used to compare the original and adopted configurations under the same conditions. | 300 benign and 300 phishing. |

The expansion manifest is stored in `data/processed/url_expansion/manifest.json`. The training and experiment records are in `reports/model_evaluation/url_expansion_experiment.json`, `url_recall_tradeoff.json` and `url_recall_followup.json`. PhreshPhish is attributed to Dalton et al. and distributed under CC BY 4.0. [PhreshPhish dataset](https://huggingface.co/datasets/phreshphish/phreshphish)

The deployed artifact is `models/url_expansion/url_xgboost_v2.joblib`. The unweighted XGBoost classifier uses the same 15 URL features described in Section 5.2. The balanced experimental training sample provided equal representation for both classes, so the adopted configuration used no additional class weighting or oversampling. The balanced test reflects a controlled comparison. It does not estimate phishing prevalence or precision in a live inbox.

The follow-up procedure set a validation recall target of 84% and minimized validation false positives subject to that target. At the adopted cutoff of 0.492759, validation yielded 256 true positives, 44 false negatives, 269 true negatives and 31 false positives. The following test metrics use the fixed operating points for both models.

| Configuration | TN | FP | FN | TP | Precision | Recall | F1 | Average precision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original PhiUSIIL XGBoost | 4 | 296 | 105 | 195 | 39.71% | 65.00% | 49.30% | 36.04% |
| Deployed PhreshPhish XGBoost v2 | 266 | 34 | 46 | 254 | 88.19% | 84.67% | 86.39% | 95.21% |

On the same follow-up test, v2 reduced false positives by 262 and detected 59 additional phishing URLs. It still missed 46 phishing URLs. The recorded metrics were reproduced from the deployed artifact and the stored 600-row feature sample. Because the original and follow-up experiments share the broader PhreshPhish source for v2, the follow-up is domain-disjoint evidence within that source. External deployment performance still requires independent labeled data.

In a saved Gmail smoke check of 10 messages, the detector flagged 49 of 63 extracted URLs across three messages. The eight observed Python, NGINX, and Microsoft documentation links stayed below the cutoff. The 39-link TikTok message still had 36 model flags across one flagged hostname, and all 10 observed Safe Links wrapper URLs were flagged. These observations have no independent Gmail labels and do not establish a Gmail false-positive rate. The dashboard now shows v2 results, groups link evidence by message and hostname, and marks known wrappers with an unverified final destination. The detail view keeps the model signal and score available for individual links.

## 6. Login anomaly classifier

### 6.1 Data characteristics

The raw login data is from the CERT/ExactData R1 synthetic organizational activity dataset. Its local documentation describes approximately 1,000 users, assigned and shared computers, logon/logoff events, and behavioral patterns. The raw logon file contains 849,579 events. Both logon and logoff records are required to build history, but only logon records are classified.

The data is synthetic and its local README explicitly states that it is unrealistic in many dimensions. The license allows research reports while restricting redistribution of raw records.

### 6.2 Cleaning and temporal feature engineering

[`prepare_logon_data_v2.py`](../prepare_logon_data_v2.py) performs the following operations:

1. Strips identifier, user, computer, and activity strings.
2. Parses CERT timestamps with a fixed month/day/year format.
3. Removes rows with invalid timestamps.
4. Removes ambiguous events sharing the same user and timestamp.
5. Sorts each user's events chronologically.
6. Builds previous-event features with `groupby(...).shift(1)`.
7. Calculates time since the previous event and uses `-1` when no previous event exists.
8. Maintains past-only computer history for each user.
9. Calculates cumulative daily login counts.
10. Retains only logon rows for classifier training.

The deployed model uses eight features:

- Month.
- Day of month.
- Hour.
- Minute.
- Day of week.
- Minutes since the user's previous event.
- Whether the computer changed from the previous event.
- Cumulative number of logons by that user on that day.

The preprocessing file has 1,000 missing `main_pc` values, corresponding to users without previous computer history. `main_pc` is not part of the deployed eight-feature model, so those missing values do not enter the classifier.

### 6.3 Ground-truth construction

The login target is generated by project rules. A `suspicious_rule_score` adds indicators such as after-hours activity, weekend activity, unusual computer use, consecutive logons, and rapid logons. A logon is labeled positive when at least two indicators are present.

This is weak supervision. The resulting model can reproduce and generalize the rule-derived label over selected features, but the label is not independent confirmation of account compromise. Therefore:

- The reported metrics measure agreement with the rule-derived target.
- They must not be described as verified attack-detection performance.
- A future evaluation should use independent incident annotations or known attack injections.
- The original deterministic rule is an essential baseline for comparison.

### 6.4 Split, classifier, and balancing

The data is split temporally:

- Training covers 2010-01-04 through 2010-12-31.
- Validation covers 2011-01-03 through 2011-02-28.
- Testing covers 2011-03-01 through 2011-05-14.

Temporal separation reflects deployment more realistically than random splitting and prevents future events from being used as training examples. Feature creation is also chronological and past-only.

| Parameter | Value |
|---|---:|
| `n_estimators` | 700 maximum |
| `best_iteration` | 512 |
| `max_depth` | 5 |
| `learning_rate` | 0.05 |
| `subsample` | 0.85 |
| `colsample_bytree` | 0.9 |
| `eval_metric` | `aucpr` |
| `early_stopping_rounds` | 35 |
| `scale_pos_weight` | 12.9384379538 |
| `random_state` | 42 |

The class weight is calculated only from training data as `negative / positive`. It increases the loss contribution of the positive class without changing the number of training rows. Validation and test data retain their natural distributions. No SMOTE, random oversampling, or undersampling is used in the deployed model. The deployed decision threshold is `0.9091595411300659`.

The Windows production collector currently reads successful logon and logoff events 4624, 4634, and 4647. Event ID 4625, failed logon, is not currently collected. Adding it requires a compatible feature definition, retraining, and validation rather than automatically treating every failure as suspicious.

## 7. Transaction fraud classifier

### 7.1 Data and cleaning

The raw credit-card dataset contains 284,807 rows:

- 284,315 normal transactions.
- 492 fraudulent transactions.
- No missing values.
- 1,081 exact duplicate rows.

[`prepare_transactions.py`](../prepare_transactions.py) removes exact duplicate rows, checks missing values, validates the target, and saves 283,726 rows:

- 283,253 normal transactions.
- 473 fraudulent transactions.

The model uses 30 numeric features: `Time`, `Amount`, and anonymized features `V1` through `V28`. The repository dataset has no account, card, or customer identifier. Account-history features, such as spending deviation or transaction frequency per customer, cannot be calculated from this file.

### 7.2 Temporal split

The processed artifacts are temporally ordered and have non-overlapping `Time` ranges:

- Training: 0 through 132,906.
- Validation: 132,907 through 151,320.
- Test: 151,321 through 172,792.

The exact script that produced these three temporal split files was not found in the repository audit. The artifacts verify temporal separation, but the split-generation code must be restored or added for full end-to-end reproducibility.

### 7.3 Classifier comparison and threshold selection

Weighted and unweighted XGBoost candidates were evaluated. The deployed candidate is unweighted and uses:

| Parameter | Value |
|---|---:|
| `n_estimators` | 1,000 maximum |
| `best_iteration` | 76 |
| `max_depth` | 5 |
| `learning_rate` | 0.05 |
| `subsample` | 0.85 |
| `colsample_bytree` | 0.85 |
| `eval_metric` | `aucpr` |
| `early_stopping_rounds` | 50 |
| `scale_pos_weight` | 1 |
| `random_state` | 42 |

The validation rule allowed at most five false positives and selected the candidate that maximized true positives. Ties were resolved by fewer false positives and then a higher threshold. Under that rule:

| Candidate | Validation threshold | TP | FP | FN | F1 |
|---|---:|---:|---:|---:|---:|
| Unweighted, selected | 0.387231 | 44 | 4 | 11 | 0.8544 |
| Weighted candidate | 0.874367 | 43 | 3 | 12 | 0.8515 |

The threshold was selected on validation data before final test measurement. Compared with the former threshold 0.44, the selected threshold detects one additional fraud case on test data while adding one false positive. No resampling was applied. This result shows that severe class imbalance does not automatically imply that oversampling or class weighting will improve the operational objective.

## 8. Why XGBoost was selected

XGBoost builds an additive ensemble of decision trees by fitting successive trees using derivatives of the loss. The implementation supports nonlinear interactions, numeric and sparse features, class weighting, probability scores, and efficient histogram-based training. [Chen and Guestrin, XGBoost](https://arxiv.org/abs/1603.02754)

It is suitable for this project because:

- URL, login, and transaction inputs are structured numeric features with nonlinear interactions.
- The email representation is a high-dimensional sparse TF-IDF matrix.
- `predict_proba` provides a continuous score that can be thresholded according to operational false-positive constraints.
- Tree ensembles generally do not require feature scaling.
- Feature subsampling, row subsampling, depth control, and early stopping reduce overfitting risk.

Its limitations include reduced interpretability, possible probability miscalibration, sensitivity to split methodology, and the risk of learning artifacts in synthetic or rule-labeled data. Section 11 reports the results against alternative classifiers on the current splits.

### 8.1 Related work

- Fette and colleagues demonstrated supervised phishing-email detection with engineered features. A later desktop-browser prototype used OAuth and the Gmail API to feed inbox messages into a BLSTM classifier and display its predictions. These studies establish precedents for supervised email detection and live Gmail integration. [Fette et al.](https://www.cs.cmu.edu/~tomasic/doc/2007/FetteSadehTomasicWWW2007.pdf) · [Gmail and BLSTM study](https://doi.org/10.24425-ijet.2023.146496)
- Research on lightweight phishing detection has paired PhiUSIIL and XGBoost with lexical URL features. This supports evaluating a URL-string-only detector for settings where page content is unavailable. [Lightweight phishing URL detection study](https://ieeexplore.ieee.org/abstract/document/11548404)
- Research on credit-card fraud highlights severe imbalance and behavior that changes over time. Precision–recall analysis makes performance on the positive class visible in imbalanced datasets. These findings motivate the temporal transaction split and reporting Average Precision alongside threshold-level measures. [Dal Pozzolo et al.](https://doi.org/10.1109/TNNLS.2017.2736643) · [Saito and Rehmsmeier](https://doi.org/10.1371/journal.pone.0118432)

## 9. Data balancing methodology

### 9.1 Techniques actually used

| Task | Training imbalance | Deployed technique | Reason |
|---|---:|---|---|
| Email | 1.67:1 | Unweighted training | Moderate imbalance; unweighted validation F1 was slightly better |
| URL | 1.34:1 | Unweighted training | Mild imbalance; weighting did not improve selected validation F1 |
| Login | 12.94:1 | `scale_pos_weight=12.9384` | Cost-sensitive learning increased positive-class importance without changing temporal data |
| Transaction | 541.65:1 | Unweighted model plus validation-selected threshold | It detected more validation fraud cases within the five-FP budget than the weighted candidate |

The project does not use SMOTE, ADASYN, random oversampling, or random undersampling in the deployed models. Validation and test sets are never balanced. Their distributions are preserved to measure realistic precision, false-positive rates, and false-negative rates.

### 9.2 Suitability of the datasets and justification for the current class balance

Each dataset supports a defined detection task through a usable input, a documented positive class, and a split appropriate to the evaluation question. Class proportions describe the difficulty of that task. The decision to apply additional balancing depends on validation performance under the intended detection objective.

| Task | Why the data is suitable | Why the current treatment is sufficient for the reported experiments |
|---|---|---|
| Email | Labeled message text supports supervised phishing detection with features that can also be extracted from Gmail messages. Grouped splits reduce overlap between similar messages. The benchmark covers general phishing. | The training split contains 4,589 phishing messages (37.39%). The unweighted XGBoost candidate achieved validation F1 of 0.9624 versus 0.9614 for the weighted candidate. The small difference gives little evidence for adding class weighting to this configuration. |
| URL | PhiUSIIL provides labeled URL strings. The detector derives features directly from those strings, which matches the inputs available during email scanning. | The training split contains 70,342 phishing URLs (42.73%). Validation F1 was 0.99489 for unweighted XGBoost and 0.99486 for the weighted candidate. The tested weighting provided no measurable practical advantage at the reported precision. |
| Login | Chronological activity records support features based on prior events. The generated labels define behavioral suspicion according to the project rules. | The training split contains 24,788 rule-positive logins (7.17%). The deployed model already addresses imbalance through a training-derived positive weight of 12.94. The unweighted candidate achieved slightly higher validation F1 (0.9240 versus 0.9232), while the weighted candidate produced fewer validation false positives (252 versus 259). These results support reporting the operating trade-off and provide limited evidence for more balancing. |
| Transaction | Labeled transactions with timestamps support evaluation on later transactions under a rare-fraud distribution. | The training split contains 366 fraud cases (0.184%). With a limit of five validation false positives, the unweighted candidate detected 44 of 55 fraud cases with four false positives. The weighted candidate detected 43 with three false positives. This supports the current choice under the stated objective, with a margin of one case. A larger independent temporal evaluation would provide stronger evidence for changing the training strategy. |

The validation and test splits keep their observed class proportions. Artificially balancing these splits would change the positive prevalence and affect the interpretation of precision and average precision. The reported experiments support retaining the current treatments. Oversampling and undersampling were outside these comparisons, so their effect remains unknown.

### 9.3 Leakage prevention principles

- Data is split before fitting the final email TF-IDF vectorizer.
- Email near-duplicate groups are kept in one split.
- URL hostnames are kept in one split.
- Login and transaction partitions are temporal.
- Class weights are derived from training labels.
- Thresholds are selected on validation data.
- Test sets are used only for final measurement in the current evaluation script.
- No sampling or preprocessing is fitted on validation or test data.

## 10. Evaluation methodology

[`evaluate_all_models.py`](../evaluate_all_models.py) loads the exact deployed model artifacts and thresholds, transforms each held-out test set with already-fitted preprocessing, executes `predict_proba`, applies the deployment threshold, and generates a consistent metrics set.

For positive class 1:

- True Positive (TP) is a correctly detected phishing, suspicious, or fraudulent example.
- True Negative (TN) is a correctly classified benign example.
- False Positive (FP) is a benign example that raises an alert.
- False Negative (FN) is a security-relevant example that is missed.

The main formulas are:

```text
Precision = TP / (TP + FP)
Recall or TPR = TP / (TP + FN)
Specificity = TN / (TN + FP)
F1 = 2 × Precision × Recall / (Precision + Recall)
FPR = FP / (FP + TN)
FNR = FN / (FN + TP)
Balanced Accuracy = (Recall + Specificity) / 2
```

Accuracy is included, but it is insufficient for highly imbalanced security data. In the transaction test set, predicting every row as normal would exceed 99.8% accuracy while detecting no fraud. Precision, recall, F1, PR-AUC, FPR, and FNR are therefore emphasized.

ROC-AUC measures ranking across thresholds using true-positive and false-positive rates. Average Precision, reported as PR-AUC in the project, summarizes the precision-recall relationship and is more informative when positive examples are rare. Macro F1 weights both classes equally, while weighted F1 weights each class by support.

## 11. Executed test results

These results were generated by the unified evaluator on the original benchmark artifacts. The URL row is historical. See Sections 4.5 and 5.4 for the deployed email and URL models.

| Model | Accuracy | Precision | Recall | F1 | Macro F1 | Balanced accuracy | ROC-AUC | PR-AUC | FPR | FNR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Email | 0.9643 | 0.9485 | 0.9563 | 0.9524 | 0.9619 | 0.9626 | 0.9944 | 0.9897 | 0.030965 | 0.0437 |
| URL | 0.9952 | 0.9989 | 0.9900 | 0.9944 | 0.9951 | 0.9946 | 0.9981 | 0.9985 | 0.000839 | 0.0100 |
| Login | 0.9890 | 0.9256 | 0.9177 | 0.9216 | 0.9579 | 0.9561 | 0.9987 | 0.9831 | 0.005600 | 0.0823 |
| Transaction | 0.9996 | 0.9024 | 0.7115 | 0.7957 | 0.8977 | 0.8557 | 0.9752 | 0.7512 | 0.000094 | 0.2885 |

### 11.1 Confusion matrices

| Model | TN | FP | FN | TP |
|---|---:|---:|---:|---:|
| Email | 1,596 | 51 | 43 | 940 |
| URL | 20,253 | 17 | 155 | 15,287 |
| Login | 64,995 | 366 | 408 | 4,552 |
| Transaction | 42,501 | 4 | 15 | 37 |

The URL row above describes the historical PhiUSIIL hostname split. Refer to Section 5.4 for the deployed URL classifier and its cross-source comparison. The transaction model misses 28.85% of test fraud cases, making recall its principal model-level improvement target.

The transaction test split contains only 52 positive cases. A single case changes recall by approximately 1.92 percentage points, so small numeric differences should be interpreted cautiously.

### 11.2 Classifier comparison on the same splits

The comparison uses the existing train, validation, and test partitions and the same feature representation for each task. Logistic Regression provides a linear baseline for URL, login, and transaction detection. Multinomial Naive Bayes provides a text baseline for nonnegative TF-IDF features. A Random Forest with 60 trees and maximum depth 12 provides a second tree-based baseline for URL features. The alternatives were fitted on training rows only. Logistic Regression uses training-fitted standardization for the numeric tasks. The comparison retains the trained XGBoost artifacts, including the existing class weighting for login.

For email, URL, and login, each candidate's threshold maximizes validation F1, with ties resolved toward the higher threshold. For transactions, each threshold maximizes validation true positives within a budget of five false positives, with ties resolved by fewer false positives and then the higher threshold. The test split supplies the reported retrospective measurements. The comparison covers the tested configurations and includes differences in the original model training procedures.

| Task | Classifier | Validation F1 | Test F1 | Test Average Precision | Test Recall | Test FP | Test FN |
|---|---|---:|---:|---:|---:|---:|---:|
| Email | XGBoost | 0.9624 | 0.9524 | 0.9897 | 0.9563 | 51 | 43 |
| Email | Multinomial Naive Bayes | 0.9601 | 0.9655 | 0.9922 | 0.9817 | 51 | 18 |
| URL | XGBoost | 0.9949 | 0.9944 | 0.9985 | 0.9900 | 17 | 155 |
| URL | Logistic Regression | 0.9875 | 0.9864 | 0.9965 | 0.9850 | 187 | 231 |
| URL | Random Forest | 0.9829 | 0.9821 | 0.9977 | 0.9751 | 163 | 385 |
| Login | XGBoost | 0.9232 | 0.9216 | 0.9831 | 0.9177 | 366 | 408 |
| Login | Logistic Regression | 0.8004 | 0.7930 | 0.7740 | 0.9885 | 2,502 | 57 |
| Transaction | XGBoost | 0.8544 | 0.7957 | 0.7512 | 0.7115 | 4 | 15 |
| Transaction | Logistic Regression | 0.6353 | 0.5679 | 0.6442 | 0.4423 | 6 | 29 |

- **URL.** XGBoost leads on F1 and produces 17 test false positives, compared with 187 for Logistic Regression and 163 for this Random Forest configuration.
- **Login.** XGBoost has higher F1 and substantially fewer test false positives. Logistic Regression has higher recall. The model comparison includes the existing XGBoost class weight, so the measured gap also reflects differences in training configuration and applies to the rule-derived labels.
- **Transaction.** The validation false-positive counts were four for XGBoost and three for Logistic Regression. On test, XGBoost detects 37 frauds with four false positives, while Logistic Regression detects 23 with six. The five-alert budget applies to validation and does not bound future test errors.

The deployed artifacts remain the reference for Section 11. The comparison was run with [compare_classifiers.py](../compare_classifiers.py). The full [CSV](../reports/model_evaluation/classifier_comparison.csv) and [JSON](../reports/model_evaluation/classifier_comparison.json) include thresholds, precision, ROC-AUC, confusion counts, and local batch prediction timings.

```powershell
& .\.venv\Scripts\python.exe -B .\compare_classifiers.py
```

## 12. Runtime integration

[`src/correlation/event_router.py`](../src/correlation/event_router.py) validates an incoming event type and sends it to the appropriate adapter. Email input is first classified by the email model. Unique HTTP/HTTPS URLs extracted from the message are then independently classified by the URL model and linked to the parent email event.

Each adapter creates a standardized `SecurityEvent` through [`src/correlation/event_schema.py`](../src/correlation/event_schema.py). The event contains:

- Stable event identifier.
- Timestamp.
- User identity supplied by the source.
- Event type.
- Detector name.
- Binary prediction.
- Model score.
- Event-level severity.
- Task-specific supporting details.

The login production path also includes Windows Security Event collection, history construction, source-aware duplicate prevention, and checkpoints. The transaction path currently accepts feature dictionaries and is dataset/demo based rather than connected to a banking API.

### 12.1 Live Gmail Inbox integration

[`scan_gmail.py`](../scan_gmail.py) adds Gmail as a live input source for the detection layer. The user authorizes a Google Desktop OAuth client in the browser. The script requests `gmail.readonly`, uses PKCE and a state check, and receives the authorization response through a loopback listener on `127.0.0.1`. The OAuth client configuration is read from a local JSON file, and the access token stays in memory for the run. [Google desktop OAuth documentation](https://developers.google.com/identity/protocols/oauth2/native-app)

1. The connector requests message IDs from the `INBOX` label. The default batch limit is 10 messages and the CLI accepts limits from 1 to 100.
2. It fetches each message in raw MIME format, decodes it, and parses it with Python's email library. It prefers the plain-text body, falls back to visible HTML text, and extracts HTTP and HTTPS links from HTML anchors. It treats links as input strings and does not open them.
3. It uses the Gmail message timestamp in UTC and passes the extracted content to the existing event router. The email model scores the message text, and the URL model scores the unique links found by the router.
4. It prints a JSON batch to the terminal after processing finishes. Each successful result includes the message's batch number, detection type, binary prediction, model score, and severity. Empty or unreadable messages have a per-message status.

The Gmail branch currently uses the router directly and reports results to standard output. The CLI uses a scan-local user label. Each invocation scans one authorized Inbox batch and starts a fresh browser authorization. Persistent account identities, incremental synchronization, scheduled scanning, SQLite ingestion of Gmail results, and dashboard display are future integration work.

### 12.2 Verification

The connector was first tested with simulated Gmail responses and the deployed models. The test covered an HTML message with an embedded link and a message without extractable text. After Google consent, a live run retrieved and processed a batch of 10 Inbox messages. The project user also confirmed that results appeared in the VS Code terminal after a separate run.

The live run verifies the path from Gmail authorization and message retrieval through classification and terminal output. The Inbox batch had no independent ground-truth labels, so it provides an integration check. The classifier metrics in Section 11 come from the held-out datasets.

## 13. Reproducibility

From the project root in PowerShell:

```powershell
& .\.venv\Scripts\python.exe -B .\evaluate_all_models.py
```

The command produces:

- `evaluation_results.json` with metrics and methodology metadata.
- `evaluation_results.csv` for tabular analysis.
- `class_distributions.csv` for all splits.
- One confusion-matrix plot per classifier.
- One ROC and precision-recall plot per classifier.
- Training and testing class-distribution plots.
- A concise generated evaluation report.

Outputs are stored in [`reports/model_evaluation`](../reports/model_evaluation). The longer document you are reading explains the complete methodology and limitations.

The recorded inference time measures local batch `predict_proba` calls. It excludes model loading, collection, parsing, feature extraction, database work, and network time. It should not be presented as end-to-end latency.

### 13.1 Reproduce the Gmail scan

Enable the Gmail API in a Google Cloud project and create a Desktop OAuth client. For an external app in Testing mode, add the Gmail account under Test users. Download the client JSON to a local location outside the repository. [Google Gmail API setup](https://developers.google.com/workspace/gmail/api/quickstart/python)

From the project root, replace the example path with the downloaded file and run:

```powershell
& .\.venv\Scripts\python.exe -B .\scan_gmail.py --credentials 'C:\path\to\desktop-oauth-client.json' --limit 3
```

Select the authorized account in the browser, grant read access, and return to the terminal. The JSON appears once the batch completes.

## 14. Methodological limitations and threats to validity

1. **Login labels are not independent ground truth.** They are derived from deterministic suspicious-behavior rules.
2. **Email grouping artifact provenance is incomplete.** The vectorizer used for grouping must be reproducibly tied to a defined corpus.
3. **URL grouping is hostname-level.** Campaign or registrable-domain leakage has not been ruled out.
4. **Transaction positives are scarce.** The test set has 52 fraud examples, producing wide uncertainty around recall.
5. **Repeated historical test consultation.** Several previous experiments were reported on the same test artifacts. A future untouched holdout is needed for a completely independent final comparison.
6. **Transaction split code is missing.** Temporal ranges are verified in the artifacts, but the split-generation script is not present.
7. **No calibration study exists.** `predict_proba` values are model scores and should not be described as statistically calibrated probabilities without calibration curves and Brier scores.
8. **Dataset shift is unmeasured.** Public and synthetic datasets may differ from current financial organizations and live email traffic.
9. **Gmail integration covers one account per invocation.** It reads one authorized Inbox batch and prints results to the terminal. Account management, persistent synchronization, Outlook support, and dashboard display remain development work.
10. **Classifier performance is not system performance.** Correlation, alerting, identity mapping, recovery, and LLM reasoning need separate labeled scenario evaluation.

## 15. Recommended next experiments

1. Evaluate the deployed XGBoost email detector on fresh, independently labeled mail.
2. Compare unweighted, class-weighted, random oversampling, and carefully selected resampling strategies using training data only. Preserve validation and test distributions.
3. Add calibration curves, Brier score, and reliability analysis before interpreting scores as probabilities.
4. Create a new untouched transaction holdout or use nested temporal evaluation before further model selection.
5. Obtain independent login attack labels or construct controlled labeled attack injections and compare XGBoost with the deterministic rule baseline.
6. Restore reproducible transaction split generation and record dataset checksums and provenance metadata.
7. Measure complete single-event and batch latency, including parsing, feature extraction, prediction, persistence, and routing.
8. Evaluate end-to-end scenarios separately from individual classifier evaluation.

## 16. Defensible academic summary

The implemented detection layer uses supervised XGBoost for email, URL, login, and transaction detection. Email messages are represented with training-fitted TF-IDF features and split by near-duplicate groups. URLs use 15 lexical features and the deployed model was evaluated on domain-disjoint PhreshPhish examples. Login events use past-only temporal and behavioral features with temporal splitting and cost-sensitive learning. Transactions use anonymized numeric features, temporal partitions, and a validation-selected operational threshold.

Imbalance handling was selected empirically. Login uses `scale_pos_weight`, while email, URL, and transaction deploy unweighted models because their evaluated alternatives did not improve the selected validation objective. No synthetic resampling is claimed. Validation data is used for model and threshold decisions, and held-out test data is used for final measurement.

In the classifier comparison, XGBoost leads on F1 for URL, login, and transaction detection. Transaction detection remains the main recall improvement target, and the login results apply to rule-generated labels. These findings support documenting classifier selection by task.
