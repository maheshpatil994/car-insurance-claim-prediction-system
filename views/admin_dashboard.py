"""
views/admin_dashboard.py
The admin dashboard: metrics, customers, predictions and analytics.
"""

import pandas as pd
import streamlit as st

import auth
import database
from views.prediction import show_result

STATUS_FILTERS = {"All": None, "Approved": 1, "Rejected": 0}
MAX_PREDICTION_ROWS = 1000


def _result_text(status):
    return "Approved" if status == 1 else "Rejected"


def _percent(part, whole):
    return part / whole * 100 if whole else 0.0


# ---------- Tab 1: Overview ----------
def _render_overview():
    if not auth.require_admin():                 # role check before this admin operation
        return
    try:
        summary = database.get_admin_summary()
    except database.DatabaseError as error:
        st.error(str(error))
        return

    total, approved, rejected = summary["predictions"], summary["approved"], summary["rejected"]

    row1 = st.columns(3)
    row1[0].metric("Total Registered Customers", summary["customers"])
    row1[1].metric("Total Predictions", total)
    row1[2].metric("Approval Percentage", f"{_percent(approved, total):.1f}%")

    row2 = st.columns(3)
    row2[0].metric("Total Approved Claims", approved)
    row2[1].metric("Total Rejected Claims", rejected)
    row2[2].metric("Rejection Percentage", f"{_percent(rejected, total):.1f}%")

    if total == 0:
        st.info("No predictions have been made yet.")
        return

    st.subheader("Approved vs Rejected")
    st.bar_chart(pd.DataFrame({"Predictions": [approved, rejected]}, index=["Approved", "Rejected"]))


# ---------- Tab 2: Customers ----------
def _render_customers():
    if not auth.require_admin():
        return

    st.subheader("Registered Customers")
    search = st.text_input("Search by name or email", key="admin_customer_search")

    try:
        customers = database.search_customers(search)
    except database.DatabaseError as error:
        st.error(str(error))
        return

    if not customers:
        st.info("No customers found.")
        return

    st.write(f"**{len(customers)}** customer(s) found.")
    table = pd.DataFrame(
        {
            "ID": [c["id"] for c in customers],
            "Full Name": [c["full_name"] for c in customers],
            "Email": [c["email"] for c in customers],
            "Phone": [c["phone"] for c in customers],
            "Registered On": [c["created_at"] for c in customers],
            "Predictions": [c["prediction_count"] for c in customers],
            "Last Prediction": [c["last_prediction"] or "-" for c in customers],
        }
    )
    st.dataframe(table, hide_index=True)

    # ----- One customer: registration details and prediction records -----
    st.subheader("Customer Details")
    labels = {c["id"]: f"{c['full_name']} ({c['email']})" for c in customers}
    customer_id = st.selectbox(
        "Select a customer", options=list(labels),
        format_func=lambda cid: labels[cid], key="admin_selected_customer",
    )
    customer = next(c for c in customers if c["id"] == customer_id)

    # A table is used (not Markdown), so text typed by the customer can never be formatted
    st.dataframe(
        pd.DataFrame(
            {
                "Field": ["Full Name", "Email", "Phone", "Registered On"],
                "Value": [customer["full_name"], customer["email"], customer["phone"], customer["created_at"]],
            }
        ),
        hide_index=True,
    )

    try:
        predictions = database.get_predictions_by_user(customer_id)
    except database.DatabaseError as error:
        st.error(str(error))
        return
    if not predictions:
        st.info("This customer has not made any predictions yet.")
        return

    for number, row in enumerate(reversed(predictions), start=1):
        row["number"] = number
    st.write(f"**Prediction records ({len(predictions)}):**")
    st.dataframe(
        pd.DataFrame(
            {
                "No.": [r["number"] for r in predictions],
                "Date & Time": [r["created_at"] for r in predictions],
                "Car Type": [r["car_type"] for r in predictions],
                "Claim Amount": [f"{r['claim_amount']:,.2f}" for r in predictions],
                "Result": [_result_text(r["predicted_status"]) for r in predictions],
                "Approval Probability": [f"{r['approval_probability'] * 100:.1f}%" for r in predictions],
            }
        ),
        hide_index=True,
    )

    pred_labels = {
        r["id"]: f"No. {r['number']} | {r['created_at']} | {_result_text(r['predicted_status'])}"
        for r in predictions
    }
    prediction_id = st.selectbox(
        "View one prediction in full", options=list(pred_labels),
        format_func=lambda pid: pred_labels[pid], key="admin_selected_customer_prediction",
    )
    try:
        detail = database.get_prediction_by_id(prediction_id, customer_id)
    except database.DatabaseError as error:
        st.error(str(error))
        return
    if detail is None:
        st.error("Prediction not found.")
        return
    show_result(detail, detail["predicted_status"], detail["approval_probability"], detail["created_at"])


# ---------- Tab 3: All predictions ----------
def _render_predictions():
    if not auth.require_admin():
        return

    st.subheader("All Customer Predictions")
    col1, col2 = st.columns(2)
    with col1:
        choice = st.radio("Filter by result", list(STATUS_FILTERS), horizontal=True,
                        key="admin_status_filter")
    with col2:
        search = st.text_input("Search by customer name or email", key="admin_prediction_search")

    try:
        rows = database.get_all_predictions(
            status=STATUS_FILTERS[choice], search_text=search, limit=MAX_PREDICTION_ROWS + 1
        )
    except database.DatabaseError as error:
        st.error(str(error))
        return

    if not rows:
        st.info("No predictions match your filters.")
        return

    too_many = len(rows) > MAX_PREDICTION_ROWS
    rows = rows[:MAX_PREDICTION_ROWS]
    if too_many:
        st.caption(f"Showing the newest {MAX_PREDICTION_ROWS} matching predictions. Use the filters to narrow down.")
    else:
        st.write(f"**{len(rows)}** prediction(s) found.")

    st.dataframe(
        pd.DataFrame(
            {
                "Customer": [r["full_name"] for r in rows],
                "Email": [r["email"] for r in rows],
                "Date & Time": [r["created_at"] for r in rows],
                "Car Type": [r["car_type"] for r in rows],
                "Age": [r["age"] for r in rows],
                "Claim Amount": [f"{r['claim_amount']:,.2f}" for r in rows],
                "Result": [_result_text(r["predicted_status"]) for r in rows],
                "Approval Probability": [f"{r['approval_probability'] * 100:.1f}%" for r in rows],
            }
        ),
        hide_index=True,
    )


# ---------- Tab 4: Analytics ----------
def _render_analytics():
    if not auth.require_admin():
        return
    try:
        summary = database.get_admin_summary()
        per_day = database.get_predictions_per_day(30)
        by_car = database.get_predictions_by_car_type()
        customers = database.search_customers("")
    except database.DatabaseError as error:
        st.error(str(error))
        return

    st.subheader("Prediction Statistics")
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Predictions", summary["predictions"])
    col2.metric("Approved", summary["approved"])
    col3.metric("Rejected", summary["rejected"])

    if summary["predictions"] == 0:
        st.info("Charts will appear after customers make predictions.")
    else:
        st.write("**Predictions per day (last 30 days)**")
        st.line_chart(pd.DataFrame({"Predictions": [d["total"] for d in per_day]},
                                index=[d["day"] for d in per_day]))

        st.write("**Predictions by car type**")
        st.bar_chart(pd.DataFrame({"Predictions": [c["total"] for c in by_car]},
                                index=[c["car_type"] for c in by_car]))
        st.dataframe(
            pd.DataFrame(
                {
                    "Car Type": [c["car_type"] for c in by_car],
                    "Predictions": [c["total"] for c in by_car],
                    "Approved": [c["approved"] for c in by_car],
                    "Approval Rate": [f"{_percent(c['approved'], c['total']):.1f}%" for c in by_car],
                }
            ),
            hide_index=True,
        )

    st.subheader("Customer Activity")
    active = [c for c in customers if c["prediction_count"] > 0]
    average = summary["predictions"] / len(customers) if customers else 0.0
    col1, col2, col3 = st.columns(3)
    col1.metric("Customers With Predictions", len(active))
    col2.metric("Customers Without Predictions", len(customers) - len(active))
    col3.metric("Average Predictions per Customer", f"{average:.1f}")

    if active:
        st.write("**Most active customers**")
        top = sorted(active, key=lambda c: c["prediction_count"], reverse=True)[:5]
        st.dataframe(
            pd.DataFrame(
                {
                    "Customer": [c["full_name"] for c in top],
                    "Email": [c["email"] for c in top],
                    "Predictions": [c["prediction_count"] for c in top],
                    "Last Prediction": [c["last_prediction"] for c in top],
                }
            ),
            hide_index=True,
        )


# ---------- Page entry point ----------
def show():
    # Role check: only administrators may see this page
    if not auth.require_admin():
        return

    st.header("Admin Dashboard")
    st.caption(f"Signed in as administrator: {auth.current_user_name()}")

    tab_overview, tab_customers, tab_predictions, tab_analytics = st.tabs(
        ["Overview", "Customers", "Predictions", "Analytics"]
    )
    with tab_overview:
        _render_overview()
    with tab_customers:
        _render_customers()
    with tab_predictions:
        _render_predictions()
    with tab_analytics:
        _render_analytics()