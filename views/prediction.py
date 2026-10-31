"""
views/prediction.py
The insurance claim prediction page.
"""

import pandas as pd
import streamlit as st

import auth
import database
from utils import helpers
from utils.preprocessing import CAR_TYPES
from utils.validation import (
    ACCIDENT_RANGE,
    AGE_RANGE,
    CLAIM_AMOUNT_RANGE,
    EXPERIENCE_RANGE,
    PREVIOUS_CLAIM_RANGE,
    VIOLATION_RANGE,
    validate_prediction_inputs,
)

DISCLAIMER = (
    "This result comes from an educational machine learning model trained on a "
    "synthetic dataset. It is **not** a real insurance-company decision and is not "
    "a guarantee of claim settlement."
)


@st.cache_resource
def get_model():
    """Load the saved model once and reuse it (we never retrain in the app)."""
    return helpers.load_model()


def show_result(inputs, status, probability, created_at):
    st.divider()
    if status == 1:
        st.markdown("## :green[CLAIM APPROVED]")
    else:
        st.markdown("## :red[CLAIM REJECTED]")

    col1, col2, col3 = st.columns(3)
    col1.metric("Approval Probability", f"{probability * 100:.1f}%")
    col2.metric("Rejection Probability", f"{(1 - probability) * 100:.1f}%")
    col3.metric("Claim Amount", f"{inputs['claim_amount']:,.2f}")
    st.progress(min(max(probability, 0.0), 1.0))
    st.caption(f"Predicted on: {created_at}")

    st.subheader("Submitted Details")
    details = pd.DataFrame(
        {
            "Field": [
                "Age", "Driving Experience (years)", "Accident History", "Car Type",
                "Traffic Violations", "Previous Claims", "Claim Amount",
            ],
            "Value": [
                str(inputs["age"]), str(inputs["driving_experience"]),
                str(inputs["accident_history"]), inputs["car_type"],
                str(inputs["traffic_violations"]), str(inputs["previous_claims"]),
                f"{inputs['claim_amount']:,.2f}",
            ],
        }
    )
    st.dataframe(details, hide_index=True)
    st.warning(DISCLAIMER)


def show():
    # Access control: only logged-in customers may see this page
    if not auth.is_customer_logged_in():
        st.error("Please log in to view this page.")
        return

    st.header("Insurance Claim Prediction")
    st.write("Enter the details below and click **Predict Claim**.")
    st.caption(
        f"Accepted ranges (from the training data): age {AGE_RANGE[0]}-{AGE_RANGE[1]}, "
        f"experience up to {EXPERIENCE_RANGE[1]} years, accidents up to {ACCIDENT_RANGE[1]}, "
        f"violations up to {VIOLATION_RANGE[1]}, previous claims up to {PREVIOUS_CLAIM_RANGE[1]}, "
        f"claim amount {CLAIM_AMOUNT_RANGE[0]:,.0f} to {CLAIM_AMOUNT_RANGE[1]:,.0f}."
    )

    with st.form("prediction_form"):
        left, right = st.columns(2)
        with left:
            age = st.number_input("Age", min_value=AGE_RANGE[0], max_value=AGE_RANGE[1],
                                  value=30, step=1)
            driving_experience = st.number_input(
                "Driving Experience (years)", min_value=EXPERIENCE_RANGE[0],
                max_value=EXPERIENCE_RANGE[1], value=5, step=1)
            accident_history = st.number_input(
                "Accident History (number of accidents)", min_value=ACCIDENT_RANGE[0],
                max_value=ACCIDENT_RANGE[1], value=0, step=1)
            car_type = st.selectbox("Car Type", CAR_TYPES)
        with right:
            traffic_violations = st.number_input(
                "Traffic Violations", min_value=VIOLATION_RANGE[0],
                max_value=VIOLATION_RANGE[1], value=0, step=1)
            previous_claims = st.number_input(
                "Previous Claims", min_value=PREVIOUS_CLAIM_RANGE[0],
                max_value=PREVIOUS_CLAIM_RANGE[1], value=0, step=1)
            claim_amount = st.number_input(
                "Claim Amount", min_value=CLAIM_AMOUNT_RANGE[0],
                max_value=CLAIM_AMOUNT_RANGE[1], value=25000.0, step=500.0)
        submitted = st.form_submit_button("Predict Claim")

    if not submitted:
        return

    inputs = {
        "age": age,
        "driving_experience": driving_experience,
        "accident_history": accident_history,
        "car_type": car_type,
        "traffic_violations": traffic_violations,
        "previous_claims": previous_claims,
        "claim_amount": claim_amount,
    }

    # 1. Validate again on the server side (the widget limits alone are not enough)
    errors = validate_prediction_inputs(inputs)
    if errors:
        for message in errors:
            st.error(message)
        return

    # 2. Predict with the saved model
    try:
        model = get_model()
        status, probability = helpers.predict_claim(model, inputs)
    except helpers.ModelError as error:
        st.error(str(error))
        return

    # 3. Save for THIS customer, then read it back to show the saved date and time
    try:
        user_id = auth.current_user_id()
        prediction_id = database.save_prediction(user_id, inputs, status, probability)
        saved = database.get_prediction_by_id(prediction_id, user_id)
    except database.DatabaseError as error:
        st.error(str(error))
        return

    show_result(inputs, status, probability, saved["created_at"])