"""
views/profile.py
The customer's profile page: view, update, change password, log out.
"""

import pandas as pd
import streamlit as st

import auth
import database
from utils.validation import MIN_PASSWORD_LENGTH


def show():
    # Access control: only logged-in customers may see this page
    if not auth.is_customer_logged_in():
        st.error("Please log in to view this page.")
        return

    user_id = auth.current_user_id()
    st.header("My Profile")

    flash = st.session_state.pop("profile_flash", None)
    if flash:
        st.success(flash)

    try:
        user = database.get_user_by_id(user_id)
    except database.DatabaseError as error:
        st.error(str(error))
        return
    if user is None:
        st.error("Your account could not be found.")
        return

    # ----- View profile (we show only safe fields, never the password hash) -----
    st.subheader("Account Details")
    # A table is used (not Markdown), so text typed by the customer can never be formatted
    st.dataframe(
        pd.DataFrame(
            {
                "Field": ["Full Name", "Email", "Phone", "Member since"],
                "Value": [user["full_name"], user["email"], user["phone"], user["created_at"]],
            }
        ),
        hide_index=True,
    )

    # ----- Update name and phone -----
    st.subheader("Update Profile")
    with st.form("update_profile_form"):
        new_name = st.text_input("Full Name", value=user["full_name"])
        new_phone = st.text_input("Phone Number", value=user["phone"])
        update_clicked = st.form_submit_button("Save Changes")

    if update_clicked:
        success, messages = auth.update_profile(user_id, new_name, new_phone)
        if success:
            st.session_state["profile_flash"] = messages[0]
            st.rerun()
        else:
            for message in messages:
                st.error(message)

    # ----- Change password -----
    st.subheader("Change Password")
    with st.form("change_password_form", clear_on_submit=True):
        current_password = st.text_input("Current Password", type="password")
        new_password = st.text_input(
            "New Password",
            type="password",
            help=f"At least {MIN_PASSWORD_LENGTH} characters, with a letter and a number.",
        )
        confirm_password = st.text_input("Confirm New Password", type="password")
        password_clicked = st.form_submit_button("Change Password")

    if password_clicked:
        success, messages = auth.change_password(
            user_id, current_password, new_password, confirm_password
        )
        if success:
            st.session_state["profile_flash"] = messages[0]
            st.rerun()
        else:
            for message in messages:
                st.error(message)

    # ----- Log out -----
    st.divider()
    if st.button("Log Out"):
        auth.logout()
        st.rerun()