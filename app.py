"""
app.py
Main entry point.  Run with:  streamlit run app.py
"""

import logging

import streamlit as st

import auth
import database
from utils.validation import MIN_PASSWORD_LENGTH
from views import admin_dashboard, customer_dashboard, history, prediction, profile

logger = logging.getLogger(__name__)

st.set_page_config(
    page_title="Car Insurance Claim Prediction",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Small style touch: blue-accented cards for st.metric (colours come from .streamlit/config.toml)
st.markdown(
    """
    <style>
    div[data-testid="stMetric"] {
        background-color: #F0F4F8;
        border: 1px solid #D6E0EC;
        border-left: 5px solid #1E5AA8;
        border-radius: 8px;
        padding: 12px 16px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def setup_database():
    """Create the database tables once per server start."""
    database.init_db()
    return True


try:
    setup_database()
except database.DatabaseError:
    st.error("The database could not be started. Please contact the administrator.")
    st.stop()

auth.init_session()


# ---------- Public pages ----------
def show_home():
    st.title("🚗 Car Insurance Claim Prediction System")
    st.write(
        "Enter your car insurance details and get an instant machine-learning "
        "prediction of whether a claim is likely to be **Approved** or **Rejected**."
    )
    st.subheader("How it works")
    st.markdown(
        """
1. **Register** and **log in** as a customer.
2. Enter your driver, car and claim details.
3. The Random Forest model predicts the claim outcome with a probability.
4. Every prediction is saved in your personal history.
        """
    )
    st.warning(
        "This is an educational project. The model is trained on a synthetic dataset, "
        "so its results are **not** real insurance decisions and do not guarantee "
        "claim settlement."
    )


def show_register():
    st.header("Customer Registration")
    with st.form("register_form"):
        full_name = st.text_input("Full Name")
        email = st.text_input("Email Address")
        phone = st.text_input("Phone Number", placeholder="10-digit mobile number")
        password = st.text_input(
            "Password",
            type="password",
            help=f"At least {MIN_PASSWORD_LENGTH} characters, with a letter and a number.",
        )
        confirm_password = st.text_input("Confirm Password", type="password")
        submitted = st.form_submit_button("Create Account")

    if submitted:
        success, messages = auth.register_customer(
            full_name, email, phone, password, confirm_password
        )
        if success:
            st.session_state["flash"] = messages[0]
            st.session_state["goto"] = "Customer Login"
            st.rerun()
        else:
            for message in messages:
                st.error(message)


def show_login():
    st.header("Customer Login")

    flash = st.session_state.pop("flash", None)
    if flash:
        st.success(flash)

    with st.form("login_form"):
        email = st.text_input("Email Address")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Log In")

    if submitted:
        success, message = auth.login_customer(email, password)
        if success:
            st.session_state["goto"] = "Dashboard"
            st.rerun()
        else:
            st.error(message)


def show_admin_login():
    st.header("Admin Login")
    st.caption("Authorized company staff only.")
    with st.form("admin_login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Admin Log In")

    if submitted:
        success, message = auth.login_admin(username, password)
        if success:
            st.session_state["goto"] = "Admin Dashboard"
            st.rerun()
        else:
            st.error(message)


def render_page(page):
    """Show the chosen page (each page also checks the role itself)."""
    if page == "Home":
        show_home()
    elif page == "Customer Registration":
        show_register()
    elif page == "Customer Login":
        show_login()
    elif page == "Admin Login":
        show_admin_login()
    elif page == "Dashboard":
        customer_dashboard.show()
    elif page == "Prediction":
        prediction.show()
    elif page == "Prediction History":
        history.show()
    elif page == "My Profile":
        profile.show()
    elif page == "Admin Dashboard":
        admin_dashboard.show()


# ---------- Sidebar navigation (the menu depends on the role) ----------
if "goto" in st.session_state:                        # a page asked us to switch pages
    st.session_state["nav"] = st.session_state.pop("goto")

if auth.is_admin_logged_in():
    pages = ["Admin Dashboard"]
elif auth.is_customer_logged_in():
    pages = ["Dashboard", "Prediction", "Prediction History", "My Profile"]
else:
    pages = ["Home", "Customer Registration", "Customer Login", "Admin Login"]

if st.session_state.get("nav") not in pages:
    st.session_state["nav"] = pages[0]

st.sidebar.title("🚗 Claim Predictor")
selected_page = st.sidebar.radio("Navigation", pages, key="nav")

if auth.is_logged_in():
    role_label = "Admin" if auth.is_admin_logged_in() else "Customer"
    st.sidebar.write(f"Logged in as **{auth.current_user_name()}** ({role_label})")
    if st.sidebar.button("Logout"):
        auth.logout()
        st.rerun()

# ---------- Run the page, and never show raw error details to the user ----------
try:
    render_page(selected_page)
except Exception as error:
    # Streamlit uses special exceptions internally for st.rerun() and st.stop(): let them pass
    if type(error).__name__ in ("RerunException", "StopException"):
        raise
    logger.exception("Unexpected error on page '%s'", selected_page)   # details go to the terminal
    st.error("Something went wrong. Please try again, or contact the administrator.")