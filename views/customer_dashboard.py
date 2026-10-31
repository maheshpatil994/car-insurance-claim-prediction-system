"""
views/customer_dashboard.py
The customer's personal dashboard.
"""

import pandas as pd
import streamlit as st

import auth
import database


def show():
    # Access control: only logged-in customers may see this page
    if not auth.is_customer_logged_in():
        st.error("Please log in to view this page.")
        return

    user_id = auth.current_user_id()          # taken from the session, never from user input
    st.header(f"Welcome, {auth.current_user_name()}!")
    st.caption("Your personal claim prediction summary")

    try:
        counts = database.get_prediction_counts_by_user(user_id)
        recent = database.get_recent_predictions_by_user(user_id, limit=5)
    except database.DatabaseError as error:
        st.error(str(error))
        return

    # ----- Metric cards -----
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Predictions", counts["total"])
    col2.metric("Approved Claims", counts["approved"])
    col3.metric("Rejected Claims", counts["rejected"])

    if counts["total"] == 0:
        st.info("You have not made any predictions yet. Open the Prediction page to get started.")
        return

    # ----- Charts -----
    left, right = st.columns(2)

    with left:
        st.subheader("Approved vs Rejected")
        outcome_df = pd.DataFrame(
            {"Predictions": [counts["approved"], counts["rejected"]]},
            index=["Approved", "Rejected"],
        )
        st.bar_chart(outcome_df)

    with right:
        st.subheader("Approval Probability (Recent)")
        oldest_first = list(reversed(recent))
        probability_df = pd.DataFrame(
            {"Approval probability (%)": [p["approval_probability"] * 100 for p in oldest_first]},
            index=range(1, len(oldest_first) + 1),
        )
        st.line_chart(probability_df)
        st.caption("Your last predictions, from oldest to newest.")

    # ----- Recent predictions table -----
    st.subheader("Recent Predictions")
    table = pd.DataFrame(
        {
            "Date & Time": [p["created_at"] for p in recent],
            "Car Type": [p["car_type"] for p in recent],
            "Claim Amount": [f"{p['claim_amount']:,.2f}" for p in recent],
            "Result": ["Approved" if p["predicted_status"] == 1 else "Rejected" for p in recent],
            "Approval Probability": [f"{p['approval_probability'] * 100:.1f}%" for p in recent],
        }
    )
    st.dataframe(table, hide_index=True)
    st.caption("Results come from an educational model, not from a real insurance company.")