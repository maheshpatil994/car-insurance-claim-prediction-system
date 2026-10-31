"""
auth.py
Password hashing, customer registration/login, and session handling.
"""

import hashlib
import hmac
import secrets
import threading
import time

import streamlit as st

import database
from utils.validation import (
    normalize_phone,
    validate_full_name,
    validate_password,
    validate_phone,
    validate_registration,
)

HASH_ALGORITHM = "pbkdf2_sha256"
HASH_ITERATIONS = 600_000   # slow on purpose, so password guessing is expensive
SALT_BYTES = 16

# Login protection: too many wrong passwords lock the account for a while
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_SECONDS = 300
_failed_logins = {}                 # "customer:email" -> [failure_count, time_of_last_failure]
_failed_lock = threading.Lock()     # the app can serve several users at the same time


# ---------- Password hashing ----------
def hash_password(password):
    """Turn a password into a salted hash:  algorithm$iterations$salt$hash"""
    salt = secrets.token_bytes(SALT_BYTES)       # random salt, different for every user
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, HASH_ITERATIONS)
    return f"{HASH_ALGORITHM}${HASH_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password, stored_hash):
    """Check a typed password against the stored hash."""
    try:
        algorithm, iterations, salt_hex, digest_hex = stored_hash.split("$")
        if algorithm != HASH_ALGORITHM:
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iterations))
    except (ValueError, AttributeError):
        return False
    return hmac.compare_digest(actual, expected)   # constant-time comparison


# ---------- Login attempt limiting ----------
def _lockout_message(key):
    """Return a message if this account is temporarily locked, otherwise None."""
    with _failed_lock:
        entry = _failed_logins.get(key)
        if not entry:
            return None
        count, last_failure = entry
        elapsed = time.time() - last_failure
        if elapsed >= LOCKOUT_SECONDS:          # the waiting time is over: start fresh
            del _failed_logins[key]
            return None
        if count >= MAX_FAILED_ATTEMPTS:
            minutes = int((LOCKOUT_SECONDS - elapsed) // 60) + 1
            return f"Too many failed attempts. Please try again in {minutes} minute(s)."
    return None


def _record_failed_login(key):
    with _failed_lock:
        now = time.time()
        if len(_failed_logins) > 1000:          # keep the dictionary small
            for old_key in [k for k, v in _failed_logins.items() if now - v[1] >= LOCKOUT_SECONDS]:
                del _failed_logins[old_key]
        count = _failed_logins.get(key, [0, now])[0] + 1
        _failed_logins[key] = [count, now]


def _clear_failed_logins(key):
    with _failed_lock:
        _failed_logins.pop(key, None)


# ---------- Session handling ----------
def init_session():
    """Make sure the login-state keys exist."""
    st.session_state.setdefault("role", None)        # None, "customer" or "admin"
    st.session_state.setdefault("user_id", None)     # set only for customers
    st.session_state.setdefault("admin_id", None)    # set only for admins
    st.session_state.setdefault("user_name", None)


def _start_customer_session(user):
    st.session_state["role"] = "customer"
    st.session_state["user_id"] = user["id"]
    st.session_state["admin_id"] = None              # roles never mix
    st.session_state["user_name"] = user["full_name"]


def _start_admin_session(admin):
    st.session_state["role"] = "admin"
    st.session_state["admin_id"] = admin["id"]
    st.session_state["user_id"] = None               # roles never mix
    st.session_state["user_name"] = admin["username"]


def logout():
    """Forget everything about the logged-in person."""
    st.session_state.clear()
    init_session()


def is_customer_logged_in():
    return st.session_state.get("role") == "customer" and st.session_state.get("user_id") is not None


def is_admin_logged_in():
    return st.session_state.get("role") == "admin" and st.session_state.get("admin_id") is not None


def is_logged_in():
    return is_customer_logged_in() or is_admin_logged_in()


def require_admin():
    """Call at the top of every admin page/operation. Returns True only for admins."""
    if is_admin_logged_in():
        return True
    st.error("Access denied. This page is for administrators only.")
    return False


def current_user_id():
    return st.session_state.get("user_id")


def current_user_name():
    return st.session_state.get("user_name")


# ---------- Registration and login ----------
def register_customer(full_name, email, phone, password, confirm_password):
    """Returns (success, list_of_messages)."""
    errors = validate_registration(full_name, email, phone, password, confirm_password)
    if errors:
        return False, errors

    try:
        user_id = database.create_user(
            full_name, email, normalize_phone(phone), hash_password(password)
        )
    except database.DatabaseError as error:
        return False, [str(error)]

    if user_id is None:
        return False, ["This email is already registered. Please log in."]
    return True, ["Registration successful! Please log in."]


def login_customer(email, password):
    """Returns (success, message). On success the session is started."""
    if not (email or "").strip() or not password:
        return False, "Please enter your email and password."

    key = f"customer:{email.strip().lower()}"
    locked = _lockout_message(key)
    if locked:
        return False, locked

    try:
        user = database.get_user_by_email(email)
    except database.DatabaseError as error:
        return False, str(error)

    # Same message for "no such email" and "wrong password" (reveals nothing extra)
    if user is None or not verify_password(password, user["password_hash"]):
        _record_failed_login(key)
        return False, "Invalid email or password."

    _clear_failed_logins(key)
    _start_customer_session(user)
    return True, "Login successful."


# ---------- Profile management ----------
def update_profile(user_id, full_name, phone):
    """Update name and phone. Returns (success, list_of_messages)."""
    errors = [m for m in (validate_full_name(full_name), validate_phone(phone)) if m]
    if errors:
        return False, errors

    try:
        updated = database.update_user_profile(user_id, full_name, normalize_phone(phone))
    except database.DatabaseError as error:
        return False, [str(error)]

    if not updated:
        return False, ["Your profile could not be updated."]
    st.session_state["user_name"] = full_name.strip()    # keep the sidebar name in sync
    return True, ["Profile updated successfully."]


def change_password(user_id, current_password, new_password, confirm_password):
    """Verify the current password, then store the new hash. Returns (success, messages)."""
    if not current_password:
        return False, ["Please enter your current password."]

    try:
        user = database.get_user_by_id(user_id)
    except database.DatabaseError as error:
        return False, [str(error)]

    if user is None or not verify_password(current_password, user["password_hash"]):
        return False, ["Current password is incorrect."]

    errors = []
    problem = validate_password(new_password)
    if problem:
        errors.append(problem)
    if new_password != confirm_password:
        errors.append("New password and Confirm Password do not match.")
    if not errors and new_password == current_password:
        errors.append("The new password must be different from the current password.")
    if errors:
        return False, errors

    try:
        database.update_user_password(user_id, hash_password(new_password))
    except database.DatabaseError as error:
        return False, [str(error)]
    return True, ["Password changed successfully."]


# ---------- Admin login ----------
def login_admin(username, password):
    """Returns (success, message). On success an ADMIN session is started."""
    if not (username or "").strip() or not password:
        return False, "Please enter your username and password."

    key = f"admin:{username.strip().lower()}"
    locked = _lockout_message(key)
    if locked:
        return False, locked

    try:
        admin = database.get_admin_by_username(username)
    except database.DatabaseError as error:
        return False, str(error)

    # Same message for "no such admin" and "wrong password"
    if admin is None or not verify_password(password, admin["password_hash"]):
        _record_failed_login(key)
        return False, "Invalid username or password."

    _clear_failed_logins(key)
    _start_admin_session(admin)
    return True, "Login successful."