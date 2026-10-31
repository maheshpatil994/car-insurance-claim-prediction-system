"""
database.py
All SQLite code for the project lives here. No other file writes SQL.

Run with:  python database.py     (creates the database and tables)
"""

import logging
import sqlite3
from contextlib import contextmanager
from pathlib import Path

# Absolute path: the same database is used no matter which folder you start the app from
DB_PATH = Path(__file__).resolve().parent / "database" / "insurance.db"

logger = logging.getLogger(__name__)


class DatabaseError(Exception):
    """Safe error shown to the app. It never contains SQL or internal details."""


# ---------- Connection helper ----------
@contextmanager
def get_db():
    """
    Open a connection, commit if everything works, roll back if something fails,
    and always close the connection afterwards.
    """
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row            # lets us read columns by name
    conn.execute("PRAGMA foreign_keys = ON")  # SQLite ignores foreign keys unless enabled
    try:
        yield conn
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        raise                                  # callers handle duplicates / bad references
    except sqlite3.Error as error:
        conn.rollback()
        logger.error("Database error: %s", error)   # full detail goes to the log only
        raise DatabaseError("A database error occurred. Please try again.") from None
    finally:
        conn.close()


# ---------- Create tables ----------
def init_db():
    """Create all tables if they do not exist yet. Safe to run many times."""
    with get_db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name     TEXT NOT NULL,
                email         TEXT NOT NULL UNIQUE,
                phone         TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS admins (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS predictions (
                id                   INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id              INTEGER NOT NULL,
                age                  INTEGER NOT NULL,
                driving_experience   INTEGER NOT NULL,
                accident_history     INTEGER NOT NULL,
                car_type             TEXT    NOT NULL
                    CHECK (car_type IN ('Hatchback', 'Sedan', 'SUV', 'Sports')),
                traffic_violations   INTEGER NOT NULL,
                previous_claims      INTEGER NOT NULL,
                claim_amount         REAL    NOT NULL,
                predicted_status     INTEGER NOT NULL CHECK (predicted_status IN (0, 1)),
                approval_probability REAL    NOT NULL,
                created_at           TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_predictions_user_id
                ON predictions (user_id);
            """
        )


# ---------- Users (customers) ----------
def create_user(full_name, email, phone, password_hash):
    """Add a customer. Returns the new user id, or None if the email already exists."""
    try:
        with get_db() as conn:
            cursor = conn.execute(
                "INSERT INTO users (full_name, email, phone, password_hash) "
                "VALUES (?, ?, ?, ?)",
                (full_name.strip(), email.strip().lower(), phone.strip(), password_hash),
            )
            return cursor.lastrowid
    except sqlite3.IntegrityError:
        return None


def get_user_by_email(email):
    """Return the user as a dict (includes password_hash for login), or None."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?", (email.strip().lower(),)
        ).fetchone()
    return dict(row) if row else None


def get_user_by_id(user_id):
    """Return the user as a dict, or None."""
    with get_db() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


# ---------- Admins ----------
def create_admin(username, password_hash):
    """Add an admin. Returns the new admin id, or None if the username exists."""
    try:
        with get_db() as conn:
            cursor = conn.execute(
                "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
                (username.strip().lower(), password_hash),
            )
            return cursor.lastrowid
    except sqlite3.IntegrityError:
        return None


def get_admin_by_username(username):
    """Return the admin as a dict (includes password_hash for login), or None."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM admins WHERE username = ?", (username.strip().lower(),)
        ).fetchone()
    return dict(row) if row else None


# ---------- Predictions ----------
def save_prediction(user_id, inputs, predicted_status, approval_probability):
    """
    Save one prediction. `inputs` is a dict with the 7 form fields.
    Returns the new prediction id.
    """
    with get_db() as conn:
        cursor = conn.execute(
            """
            INSERT INTO predictions (
                user_id, age, driving_experience, accident_history, car_type,
                traffic_violations, previous_claims, claim_amount,
                predicted_status, approval_probability
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                inputs["age"],
                inputs["driving_experience"],
                inputs["accident_history"],
                inputs["car_type"],
                inputs["traffic_violations"],
                inputs["previous_claims"],
                inputs["claim_amount"],
                int(predicted_status),
                float(approval_probability),
            ),
        )
        return cursor.lastrowid


def get_predictions_by_user(user_id):
    """Return ONE customer's predictions, newest first."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM predictions WHERE user_id = ? ORDER BY created_at DESC, id DESC",
            (user_id,),
        ).fetchall()
    return [dict(row) for row in rows]

def get_prediction_counts_by_user(user_id):
    """Return {'total': n, 'approved': n, 'rejected': n} for ONE customer."""
    with get_db() as conn:
        row = conn.execute(
            """
            SELECT COUNT(*) AS total,
                COALESCE(SUM(predicted_status = 1), 0) AS approved,
                COALESCE(SUM(predicted_status = 0), 0) AS rejected
            FROM predictions
            WHERE user_id = ?
            """,
            (user_id,),
        ).fetchone()
    return {"total": row["total"], "approved": row["approved"], "rejected": row["rejected"]}


def get_recent_predictions_by_user(user_id, limit=5):
    """Return the newest `limit` predictions of ONE customer."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM predictions WHERE user_id = ? "
            "ORDER BY created_at DESC, id DESC LIMIT ?",
            (user_id, int(limit)),
        ).fetchall()
    return [dict(row) for row in rows]

def get_prediction_by_id(prediction_id, user_id):
    """
    Return one prediction, but ONLY if it belongs to this customer.
    (The user_id check stops one customer from opening another's record.)
    """
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM predictions WHERE id = ? AND user_id = ?",
            (prediction_id, user_id),
        ).fetchone()
    return dict(row) if row else None

def update_user_profile(user_id, full_name, phone):
    """Change a customer's name and phone. Returns True if a row was updated."""
    with get_db() as conn:
        cursor = conn.execute(
            "UPDATE users SET full_name = ?, phone = ? WHERE id = ?",
            (full_name.strip(), phone.strip(), user_id),
        )
        return cursor.rowcount == 1


def update_user_password(user_id, password_hash):
    """Store a new password hash. Returns True if a row was updated."""
    with get_db() as conn:
        cursor = conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (password_hash, user_id),
        )
        return cursor.rowcount == 1
    
def admin_count():
    """How many admin accounts exist."""
    with get_db() as conn:
        row = conn.execute("SELECT COUNT(*) AS total FROM admins").fetchone()
    return row["total"]

# ---------- Admin queries (never select password_hash) ----------
def _like_pattern(text):
    """Make a safe LIKE pattern: % and _ typed by the user are treated as plain characters."""
    escaped = text.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def get_admin_summary():
    """Overall numbers for the admin dashboard."""
    with get_db() as conn:
        row = conn.execute(
            """
            SELECT (SELECT COUNT(*) FROM users) AS customers,
                COUNT(*) AS predictions,
                COALESCE(SUM(predicted_status = 1), 0) AS approved,
                COALESCE(SUM(predicted_status = 0), 0) AS rejected
            FROM predictions
            """
        ).fetchone()
    return dict(row)


def search_customers(search_text=""):
    """
    All customers (newest first) with their prediction count and last prediction time.
    If search_text is given, match it against the name OR the email.
    """
    sql = """
        SELECT u.id, u.full_name, u.email, u.phone, u.created_at,
            COUNT(p.id) AS prediction_count,
            MAX(p.created_at) AS last_prediction
        FROM users u
        LEFT JOIN predictions p ON p.user_id = u.id
    """
    params = []
    if search_text and search_text.strip():
        sql += " WHERE u.full_name LIKE ? ESCAPE '\\' OR u.email LIKE ? ESCAPE '\\'"
        pattern = _like_pattern(search_text)
        params += [pattern, pattern]
    sql += " GROUP BY u.id ORDER BY u.created_at DESC, u.id DESC"

    with get_db() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(row) for row in rows]


def get_all_predictions(status=None, search_text="", limit=1000):
    """
    Every customer's predictions (newest first), with the customer's name and email.
    status: None = all, 1 = approved, 0 = rejected.
    """
    sql = """
        SELECT p.id, p.user_id, u.full_name, u.email,
            p.age, p.driving_experience, p.accident_history, p.car_type,
            p.traffic_violations, p.previous_claims, p.claim_amount,
            p.predicted_status, p.approval_probability, p.created_at
        FROM predictions p
        JOIN users u ON u.id = p.user_id
    """
    conditions, params = [], []
    if status in (0, 1):
        conditions.append("p.predicted_status = ?")
        params.append(status)
    if search_text and search_text.strip():
        conditions.append("(u.full_name LIKE ? ESCAPE '\\' OR u.email LIKE ? ESCAPE '\\')")
        pattern = _like_pattern(search_text)
        params += [pattern, pattern]
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY p.created_at DESC, p.id DESC LIMIT ?"
    params.append(int(limit))

    with get_db() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(row) for row in rows]


def get_predictions_per_day(days=30):
    """Number of predictions per day for the last `days` days."""
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT date(created_at) AS day, COUNT(*) AS total
            FROM predictions
            WHERE date(created_at) >= date('now', 'localtime', ?)
            GROUP BY day
            ORDER BY day
            """,
            (f"-{int(days) - 1} days",),
        ).fetchall()
    return [dict(row) for row in rows]


def get_predictions_by_car_type():
    """Prediction and approval counts for each car type."""
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT car_type,
                COUNT(*) AS total,
                COALESCE(SUM(predicted_status = 1), 0) AS approved
            FROM predictions
            GROUP BY car_type
            ORDER BY total DESC
            """
        ).fetchall()
    return [dict(row) for row in rows]

if __name__ == "__main__":
    init_db()
    print(f"Database ready: {DB_PATH}")