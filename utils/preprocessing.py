"""
utils/preprocessing.py
Shared data-preparation code for the Car Insurance Claim project.
Used by train_model.py now, and by the prediction page later.
"""

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder

# ---------- Column names (single source of truth) ----------
TARGET_COLUMN = "claim_status"

NUMERIC_COLUMNS = [
    "age",
    "driving_experience",
    "accident_history",
    "traffic_violations",
    "previous_claims",
    "claim_amount",
]

CATEGORICAL_COLUMNS = ["car_type"]

# Order used when we build input for the model
FEATURE_COLUMNS = [
    "age",
    "driving_experience",
    "accident_history",
    "car_type",
    "traffic_violations",
    "previous_claims",
    "claim_amount",
]

CAR_TYPES = ["Hatchback", "Sedan", "SUV", "Sports"]

# Split settings
TEST_SIZE = 0.20      # 80:20 split
RANDOM_STATE = 42     # fixed seed, so results are reproducible


def load_dataset(csv_path):
    """Read the CSV and return the input features (X) and the target (y)."""
    df = pd.read_csv(csv_path)

    missing = [c for c in FEATURE_COLUMNS + [TARGET_COLUMN] if c not in df.columns]
    if missing:
        raise ValueError(f"Dataset is missing required columns: {missing}")

    X = df[FEATURE_COLUMNS]
    y = df[TARGET_COLUMN]
    return X, y


def split_data(X, y):
    """80:20 train/test split that keeps the approved/rejected ratio (stratify)."""
    return train_test_split(
        X,
        y,
        test_size=TEST_SIZE,
        stratify=y,
        random_state=RANDOM_STATE,
    )


def build_preprocessor():
    """
    Create the preprocessing step (not fitted yet).
    - car_type      -> One-Hot Encoding
    - numeric cols  -> passed through unchanged (Random Forest needs no scaling)
    """
    return ColumnTransformer(
        transformers=[
            ("categorical", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_COLUMNS),
            ("numeric", "passthrough", NUMERIC_COLUMNS),
        ]
    )
    
def build_input_dataframe(inputs):
    """
    Turn one customer's form values (a dict) into a 1-row DataFrame whose
    columns are in exactly the same order the model was trained with.
    """
    return pd.DataFrame(
        [{column: inputs[column] for column in FEATURE_COLUMNS}],
        columns=FEATURE_COLUMNS,
    )