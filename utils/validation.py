"""
utils/validation.py
Input validation helpers. Each check returns an error message (text),
or None when the value is fine.
"""

import math
import re

from utils.preprocessing import CAR_TYPES

# Only plain email characters (letters, digits and . _ % + -), so no Markdown/HTML tricks
EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128
MIN_ADMIN_PASSWORD_LENGTH = 10
ADMIN_USERNAME_PATTERN = re.compile(r"^[a-z0-9_]{3,30}$")


def validate_full_name(full_name):
    name = (full_name or "").strip()
    if len(name) < 2 or len(name) > 100:
        return "Full name must be between 2 and 100 characters."
    if not all(ch.isalpha() or ch in " .'-" for ch in name):
        return "Full name can contain only letters, spaces, dots, apostrophes and hyphens."
    return None


def validate_email(email):
    value = (email or "").strip()
    if not value:
        return "Email address is required."
    if len(value) > 254 or not EMAIL_PATTERN.match(value):
        return "Please enter a valid email address."
    return None


def normalize_phone(phone):
    """Return a clean 10-digit Indian mobile number, or None if invalid."""
    digits = re.sub(r"[\s\-]", "", phone or "")
    if digits.startswith("+91"):
        digits = digits[3:]
    elif len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if re.fullmatch(r"[6-9][0-9]{9}", digits):
        return digits
    return None


def validate_phone(phone):
    if normalize_phone(phone) is None:
        return "Enter a valid 10-digit mobile number (it must start with 6, 7, 8 or 9)."
    return None


def validate_password(password):
    password = password or ""
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"Password must be at least {MIN_PASSWORD_LENGTH} characters long."
    if len(password) > MAX_PASSWORD_LENGTH:
        return f"Password must be at most {MAX_PASSWORD_LENGTH} characters long."
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        return "Password must contain at least one letter and one number."
    return None


def validate_registration(full_name, email, phone, password, confirm_password):
    """Run every registration check and return a list of error messages."""
    errors = []
    for problem in (
        validate_full_name(full_name),
        validate_email(email),
        validate_phone(phone),
        validate_password(password),
    ):
        if problem:
            errors.append(problem)
    if password != confirm_password:
        errors.append("Password and Confirm Password do not match.")
    return errors

def validate_admin_username(username):
    """Admin usernames: 3-30 characters, lowercase letters, digits and underscore."""
    if not ADMIN_USERNAME_PATTERN.match((username or "").strip().lower()):
        return "Admin username must be 3-30 characters: letters, numbers or underscore."
    return None


def validate_admin_password(password):
    """Admin passwords must be stronger than customer passwords."""
    if len(password or "") < MIN_ADMIN_PASSWORD_LENGTH:
        return f"Admin password must be at least {MIN_ADMIN_PASSWORD_LENGTH} characters long."
    return validate_password(password)


# ---------- Prediction input validation ----------
# Ranges come from the training dataset. The model has never seen values outside
# them, so its answers there would be unreliable.
AGE_RANGE = (18, 75)
EXPERIENCE_RANGE = (0, 50)
ACCIDENT_RANGE = (0, 5)
VIOLATION_RANGE = (0, 6)
PREVIOUS_CLAIM_RANGE = (0, 6)
CLAIM_AMOUNT_RANGE = (3500.0, 605000.0)
MIN_DRIVING_AGE = 18

_WHOLE_NUMBER_FIELDS = [
    ("age", "Age", AGE_RANGE),
    ("driving_experience", "Driving experience", EXPERIENCE_RANGE),
    ("accident_history", "Accident history", ACCIDENT_RANGE),
    ("traffic_violations", "Traffic violations", VIOLATION_RANGE),
    ("previous_claims", "Previous claims", PREVIOUS_CLAIM_RANGE),
]


def _is_whole_number(value):
    if isinstance(value, bool):
        return False
    try:
        return int(value) == value
    except (TypeError, ValueError):
        return False


def validate_prediction_inputs(inputs):
    """Check the 7 prediction fields. Returns a list of error messages (empty = OK)."""
    errors = []
    valid_whole = {}

    for key, label, (low, high) in _WHOLE_NUMBER_FIELDS:
        value = inputs.get(key)
        if not _is_whole_number(value):
            errors.append(f"{label} must be a whole number.")
        elif not low <= value <= high:
            errors.append(f"{label} must be between {low} and {high}.")
        else:
            valid_whole[key] = int(value)

    amount = inputs.get("claim_amount")
    low, high = CLAIM_AMOUNT_RANGE
    try:
        amount_ok = not isinstance(amount, bool) and math.isfinite(float(amount))
    except (TypeError, ValueError):
        amount_ok = False
    if not amount_ok:
        errors.append("Claim amount must be a valid number.")
    elif not low <= float(amount) <= high:
        errors.append(f"Claim amount must be between {low:,.0f} and {high:,.0f}.")

    if inputs.get("car_type") not in CAR_TYPES:
        errors.append("Please choose a valid car type.")

    # Cross-field rule: nobody has driven for longer than (age - 18) years
    if "age" in valid_whole and "driving_experience" in valid_whole:
        if valid_whole["driving_experience"] > valid_whole["age"] - MIN_DRIVING_AGE:
            errors.append(
                "Driving experience is too high for this age. "
                f"It cannot be more than age minus {MIN_DRIVING_AGE}."
            )
    return errors