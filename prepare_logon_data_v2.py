from pathlib import Path

import pandas as pd


# --------------------------------------------------
# 1. Define input and output paths
# --------------------------------------------------

input_path = Path("data/raw/logins/logon.csv")

output_folder = Path("data/processed")
output_folder.mkdir(parents=True, exist_ok=True)

output_path = output_folder / "logon_features.csv"


# --------------------------------------------------
# 2. Check that the dataset exists
# --------------------------------------------------

if not input_path.exists():
    raise FileNotFoundError(
        f"Logon dataset was not found: {input_path.resolve()}"
    )


# --------------------------------------------------
# 3. Load the dataset
# --------------------------------------------------

print("Loading logon dataset...")

df = pd.read_csv(input_path)

print("Dataset loaded successfully.")
print("Original shape:", df.shape)
print("Columns:", df.columns.tolist())


# --------------------------------------------------
# 4. Clean text columns
# --------------------------------------------------

text_columns = [
    "id",
    "user",
    "pc",
    "activity",
]

for column in text_columns:
    df[column] = df[column].astype(str).str.strip()


# --------------------------------------------------
# 5. Convert date column to datetime
# CERT R1 uses month/day/year format
# Example: 01/04/2010 = January 4, 2010
# --------------------------------------------------

df["datetime"] = pd.to_datetime(
    df["date"],
    format="%m/%d/%Y %H:%M:%S",
    errors="coerce",
)

invalid_dates = df["datetime"].isna().sum()

print("\nInvalid datetime values:", invalid_dates)

if invalid_dates > 0:
    print("Removing rows with invalid datetime values...")
    df = df.dropna(subset=["datetime"]).copy()


# Original date text is no longer required
df = df.drop(columns=["date"])


# --------------------------------------------------
# 6. Extract time-based features
# --------------------------------------------------

df["year"] = df["datetime"].dt.year
df["month"] = df["datetime"].dt.month
df["day"] = df["datetime"].dt.day
df["hour"] = df["datetime"].dt.hour
df["minute"] = df["datetime"].dt.minute
df["day_of_week"] = df["datetime"].dt.dayofweek

# Monday = 0, Sunday = 6
df["is_weekend"] = (
    df["day_of_week"] >= 5
).astype(int)


# --------------------------------------------------
# 7. Mark after-hours activity
# Normal working hours are assumed to be:
# 07:00 until before 19:00
# --------------------------------------------------

df["is_after_hours"] = (
    (df["hour"] < 7)
    | (df["hour"] >= 19)
).astype(int)


# --------------------------------------------------
# 8. Encode activity type
# Logon = 1
# Logoff = 0
# --------------------------------------------------

df["activity_encoded"] = (
    df["activity"]
    .map(
        {
            "Logon": 1,
            "Logoff": 0,
        }
    )
)

unknown_activities = df["activity_encoded"].isna().sum()

if unknown_activities > 0:
    print(
        "\nWarning: Unknown activity values:",
        unknown_activities,
    )


# --------------------------------------------------
# 9. Sort events by user and time
# --------------------------------------------------

# Exclude ambiguous simultaneous events:
# their actual order cannot be determined from timestamps or IDs.
ambiguous = df.duplicated(
    subset=["user", "datetime"],
    keep=False,
)

print("Ambiguous simultaneous events excluded:", int(ambiguous.sum()))
df = df.loc[~ambiguous].copy()

df = df.sort_values(
    by=["user", "datetime"],
    kind="stable",
).reset_index(drop=True)


# --------------------------------------------------
# 10. Get previous event information for each user
# --------------------------------------------------

df["previous_activity"] = (
    df.groupby("user")["activity"].shift(1)
)

df["previous_datetime"] = (
    df.groupby("user")["datetime"].shift(1)
)

df["previous_pc"] = (
    df.groupby("user")["pc"].shift(1)
)


# --------------------------------------------------
# 11. Calculate time since previous event
# --------------------------------------------------

df["minutes_since_previous_event"] = (
    (
        df["datetime"]
        - df["previous_datetime"]
    )
    .dt.total_seconds()
    .div(60)
)

# First event for each user has no previous event
df["minutes_since_previous_event"] = (
    df["minutes_since_previous_event"]
    .fillna(-1)
)


# --------------------------------------------------
# 12. Detect consecutive logons
# Logon directly after another Logon
# --------------------------------------------------

df["consecutive_logon"] = (
    (df["activity"] == "Logon")
    & (df["previous_activity"] == "Logon")
).astype(int)


# --------------------------------------------------
# 13. Detect rapid repeated logons
# Current activity is Logon and the previous event
# occurred within 10 minutes
# --------------------------------------------------

df["rapid_logon"] = (
    (df["activity"] == "Logon")
    & (df["minutes_since_previous_event"] >= 0)
    & (df["minutes_since_previous_event"] <= 10)
).astype(int)


# --------------------------------------------------
# 14. Determine the usual PC from past logons only
# --------------------------------------------------
from collections import Counter, defaultdict

pc_history = defaultdict(Counter)
usual_pcs = []
unusual_flags = []

for user, pc, activity in zip(
    df["user"], df["pc"], df["activity"]
):
    history = pc_history[user]

    if history:
        usual_pc = history.most_common(1)[0][0]
        unusual = int(pc != usual_pc)
    else:
        usual_pc = None
        unusual = 0

    usual_pcs.append(usual_pc)
    unusual_flags.append(unusual)

    if activity == "Logon":
        history[pc] += 1

df["main_pc"] = usual_pcs
df["is_unusual_pc"] = unusual_flags


# --------------------------------------------------
# 16. Detect switching between PCs
# --------------------------------------------------

df["pc_changed"] = (
    df["previous_pc"].notna()
    & (df["pc"] != df["previous_pc"])
).astype(int)


# --------------------------------------------------
# 17. Count daily logons for each user
# --------------------------------------------------

df["event_date"] = df["datetime"].dt.date

# Count logons observed up to and including the current event.
# No future events are used.
df["daily_logon_count"] = (
    df["activity"].eq("Logon")
    .astype(int)
    .groupby([df["user"], df["event_date"]])
    .cumsum()
)


# --------------------------------------------------
# 18. Rule-based suspicious score
# --------------------------------------------------

df["suspicious_rule_score"] = (
    df["is_after_hours"]
    + df["is_weekend"]
    + df["is_unusual_pc"]
    + df["consecutive_logon"]
    + df["rapid_logon"]
)


# --------------------------------------------------
# 19. Generate the initial label
#
# Only Logon events are classified.
#
# label:
# 0 = Normal
# 1 = Suspicious
#
# An event is suspicious if at least two
# suspicious indicators are present.
# --------------------------------------------------

df["label"] = (
    (df["activity"] == "Logon")
    & (df["suspicious_rule_score"] >= 2)
).astype(int)


# --------------------------------------------------
# 20. Keep only Logon events for model training
# Logoff events helped us create behavioral features,
# but the model will classify login attempts.
# --------------------------------------------------

logon_df = df[
    df["activity"] == "Logon"
].copy()


# --------------------------------------------------
# 21. Remove temporary columns
# --------------------------------------------------

columns_to_remove = [
    "previous_activity",
    "previous_datetime",
    "previous_pc",
    "event_date",
]

logon_df = logon_df.drop(
    columns=columns_to_remove
)


# --------------------------------------------------
# 22. Save the processed dataset
# --------------------------------------------------

logon_df.to_csv(
    output_path,
    index=False,
)

print("\nProcessing completed successfully.")

print("\nProcessed shape:")
print(logon_df.shape)

print("\nLabel distribution:")
print(logon_df["label"].value_counts())

print("\nLabel percentages:")
print(
    logon_df["label"]
    .value_counts(normalize=True)
    .mul(100)
)

print("\nAfter-hours logons:")
print(logon_df["is_after_hours"].value_counts())

print("\nUnusual-PC logons:")
print(logon_df["is_unusual_pc"].value_counts())

print("\nConsecutive logons:")
print(logon_df["consecutive_logon"].value_counts())

print("\nRapid logons:")
print(logon_df["rapid_logon"].value_counts())

print("\nProcessed dataset saved in:")
print(output_path)