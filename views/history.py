"""
views/history.py
The customer's prediction history page.
"""

import pandas as pd
import streamlit as st

import auth
import database
from views.prediction import show_result

FILTER_OPTIONS = {"All": None, "Approved": 1, "Rejected": 0}


def _result_text(status):
    return "Approved" if status == 1 else "Rejected"


def show():
    # Access control: only logged-in customers may see this page
    if not auth.is_customer_logged_in():
        st.error("Please log in to view this page.")
        return

    user_id = auth.current_user_id()
    st.header("Prediction History")

    try:
        all_rows = database.get_predictions_by_user(user_id)    # only THIS customer's rows
    except database.DatabaseError as error:
        st.error(str(error))
        return

    if not all_rows:
        st.info("You have not made any predictions yet. Open the Prediction page to get started.")
        return

    # Give each prediction a personal number: the oldest is No. 1
    for number, row in enumerate(reversed(all_rows), start=1):
        row["number"] = number

    choice = st.radio("Filter by result", list(FILTER_OPTIONS), horizontal=True)
    wanted = FILTER_OPTIONS[choice]
    rows = all_rows if wanted is None else [r for r in all_rows if r["predicted_status"] == wanted]

    if not rows:
        st.info(f"No {choice.lower()} predictions found.")
        return

    st.write(f"Showing **{len(rows)}** of {len(all_rows)} predictions (newest first).")
    table = pd.DataFrame(
        {
            "No.": [r["number"] for r in rows],
            "Date & Time": [r["created_at"] for r in rows],
            "Car Type": [r["car_type"] for r in rows],
            "Claim Amount": [f"{r['claim_amount']:,.2f}" for r in rows],
            "Result": [_result_text(r["predicted_status"]) for r in rows],
            "Approval Probability": [f"{r['approval_probability'] * 100:.1f}%" for r in rows],
        }
    )
    st.dataframe(table, hide_index=True)

    # ----- Full details of one prediction -----
    st.subheader("View Full Details")
    labels = {
        r["id"]: f"No. {r['number']} | {r['created_at']} | {_result_text(r['predicted_status'])} | {r['car_type']}"
        for r in rows
    }
    selected_id = st.selectbox("Select a prediction", options=list(labels), format_func=lambda pid: labels[pid])

    # Look it up again with the user_id check, never trusting the id alone
    try:
        detail = database.get_prediction_by_id(selected_id, user_id)
    except database.DatabaseError as error:
        st.error(str(error))
        return
    if detail is None:
        st.error("Prediction not found.")
        return

    show_result(detail, detail["predicted_status"], detail["approval_probability"], detail["created_at"])