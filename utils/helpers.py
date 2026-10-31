"""
utils/helpers.py
Model loading and prediction helpers.
"""

import logging
from pathlib import Path

import joblib

from utils.preprocessing import build_input_dataframe

logger = logging.getLogger(__name__)

# Absolute path, so it works no matter which folder you start the app from.
# (Same file that train_model.py saves.)
BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_PATH = BASE_DIR / "models" / "insurance_model.joblib"


class ModelError(Exception):
    """Safe error for the app. It never shows internal details."""


def load_model(path=MODEL_PATH):
    """Load the saved pipeline (preprocessing + Random Forest)."""
    if not Path(path).exists():
        raise ModelError("The prediction model was not found. Run 'python train_model.py' first.")
    try:
        return joblib.load(path)
    except Exception as error:
        logger.error("Could not load model: %s", error)
        raise ModelError("The prediction model could not be loaded.") from None


def predict_claim(model, inputs):
    """
    Predict for ONE customer.
    Returns (status, approval_probability): status is 1 = Approved, 0 = Rejected.
    """
    try:
        row = build_input_dataframe(inputs)
        status = int(model.predict(row)[0])
        approved_column = list(model.classes_).index(1)     # find the "Approved" column
        probability = float(model.predict_proba(row)[0][approved_column])
    except Exception as error:
        logger.error("Prediction failed: %s", error)
        raise ModelError("The prediction could not be completed. Please try again.") from None
    return status, probability