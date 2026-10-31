"""
tests/test_project.py
Automated tests for the Car Insurance Claim Prediction System.

Run from the project root with:
    python -m unittest tests.test_project -v

Every test uses a temporary database, so your real database is never touched.
"""

import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import auth
import database
from utils import helpers
from utils.validation import (
    normalize_phone,
    validate_admin_password,
    validate_admin_username,
    validate_email,
    validate_full_name,
    validate_password,
    validate_prediction_inputs,
    validate_registration,
)

REAL_HASH_ITERATIONS = auth.HASH_ITERATIONS

GOOD_INPUTS = {
    "age": 40, "driving_experience": 15, "accident_history": 0, "car_type": "Sedan",
    "traffic_violations": 0, "previous_claims": 0, "claim_amount": 20000.0,
}


class BaseTestCase(unittest.TestCase):
    """Gives every test a fresh temporary database and a plain-dictionary session."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = database.DB_PATH
        database.DB_PATH = Path(self.temp_dir.name) / "test.db"
        database.init_db()

        self.original_st = auth.st
        auth.st = SimpleNamespace(session_state={}, error=mock.Mock())
        auth.init_session()
        auth._failed_logins.clear()
        auth.HASH_ITERATIONS = 1000          # fast hashing for tests only

    def tearDown(self):
        auth.HASH_ITERATIONS = REAL_HASH_ITERATIONS
        auth.st = self.original_st
        database.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def register_asha(self):
        return auth.register_customer(
            "Asha Patil", "asha@example.com", "9876543210", "Secret123", "Secret123"
        )


# ---------------------------------------------------------------- validation
class ValidationTests(unittest.TestCase):
    def test_full_name(self):
        self.assertIsNone(validate_full_name("Asha Patil"))
        self.assertIsNone(validate_full_name("Mary-Ann O'Neil"))
        for bad in ["A", "R2D2", "x" * 101, "", None]:
            self.assertIsNotNone(validate_full_name(bad), bad)

    def test_email(self):
        self.assertIsNone(validate_email("asha.patil+test@example.co.in"))
        for bad in ["abc", "a@b", "", "a b@x.com", "[x](http://evil.example)@x.com",
                    "a*b*c@x.com", ":red[boom]@x.com", "$x$@x.com"]:
            self.assertIsNotNone(validate_email(bad), bad)

    def test_phone_normalization(self):
        self.assertEqual(normalize_phone("+91 98765-43210"), "9876543210")
        self.assertEqual(normalize_phone("09876543210"), "9876543210")
        self.assertEqual(normalize_phone("919876543210"), "9876543210")
        for bad in ["5876543210", "12345", "", None, "98765abcde"]:
            self.assertIsNone(normalize_phone(bad), bad)

    def test_password(self):
        self.assertIsNone(validate_password("Secret123"))
        for bad in ["short1", "onlyletters", "12345678", "", None, "a1" * 100]:
            self.assertIsNotNone(validate_password(bad), bad)

    def test_registration_collects_all_errors(self):
        errors = validate_registration("A", "bad", "123", "short", "different")
        self.assertEqual(len(errors), 5)
        self.assertEqual(validate_registration("Asha Patil", "a@x.com", "9876543210",
                                            "Secret123", "Secret123"), [])

    def test_admin_validators(self):
        self.assertIsNone(validate_admin_username("main_admin1"))
        self.assertIsNotNone(validate_admin_username("ab"))
        self.assertIsNotNone(validate_admin_username("bad name"))
        self.assertIsNone(validate_admin_password("Strong12345"))
        self.assertIsNotNone(validate_admin_password("Short123"))

    def test_prediction_inputs_valid(self):
        self.assertEqual(validate_prediction_inputs(GOOD_INPUTS), [])

    def test_prediction_inputs_invalid(self):
        bad_cases = [
            {"age": 17}, {"age": 76}, {"accident_history": 6}, {"claim_amount": 1e9},
            {"claim_amount": float("nan")}, {"claim_amount": 100.0},
            {"car_type": "Truck"}, {"accident_history": 2.5}, {"traffic_violations": "x"},
            {"age": True},
            {"age": 30, "driving_experience": 20},        # more experience than age allows
        ]
        for change in bad_cases:
            errors = validate_prediction_inputs(dict(GOOD_INPUTS, **change))
            self.assertTrue(errors, f"should be rejected: {change}")


# ------------------------------------------------------------------- hashing
class PasswordHashTests(unittest.TestCase):
    def test_default_iterations_are_strong(self):
        self.assertGreaterEqual(REAL_HASH_ITERATIONS, 100_000)

    def test_hash_and_verify(self):
        with mock.patch.object(auth, "HASH_ITERATIONS", 1000):
            first, second = auth.hash_password("Secret123"), auth.hash_password("Secret123")
            self.assertNotEqual(first, second)                       # random salt
            self.assertNotIn("Secret123", first)
            self.assertTrue(auth.verify_password("Secret123", first))
            self.assertFalse(auth.verify_password("secret123", first))
            self.assertFalse(auth.verify_password("Secret123", "not-a-hash"))
            self.assertFalse(auth.verify_password("Secret123", None))


# ------------------------------------------------------------------ database
class DatabaseTests(BaseTestCase):
    def make_user(self, name, email):
        return database.create_user(name, email, "9876543210", "hash")

    def test_duplicate_email_and_case_insensitive_lookup(self):
        self.assertIsNotNone(self.make_user("Asha", "Asha@Example.com "))
        self.assertIsNone(self.make_user("Other", "asha@example.com"))
        self.assertEqual(database.get_user_by_email("ASHA@EXAMPLE.COM")["full_name"], "Asha")

    def test_sql_injection_text_is_just_text(self):
        self.make_user("Asha", "asha@example.com")
        self.assertIsNone(database.get_user_by_email("' OR '1'='1"))
        self.assertEqual(database.get_all_predictions(search_text="'; DROP TABLE users;--"), [])
        self.assertIsNotNone(database.get_user_by_email("asha@example.com"))   # table still there

    def test_foreign_key_and_check_constraints(self):
        user_id = self.make_user("Asha", "asha@example.com")
        with self.assertRaises(sqlite3.IntegrityError):
            database.save_prediction(999, GOOD_INPUTS, 1, 0.5)               # no such user
        with self.assertRaises(sqlite3.IntegrityError):
            database.save_prediction(user_id, dict(GOOD_INPUTS, car_type="Truck"), 1, 0.5)

    def test_customers_only_see_their_own_predictions(self):
        asha, bob = self.make_user("Asha", "a@x.com"), self.make_user("Bob", "b@x.com")
        asha_pred = database.save_prediction(asha, GOOD_INPUTS, 1, 0.8)
        database.save_prediction(bob, GOOD_INPUTS, 0, 0.2)
        self.assertEqual(len(database.get_predictions_by_user(asha)), 1)
        self.assertEqual(database.get_prediction_counts_by_user(bob),
                        {"total": 1, "approved": 0, "rejected": 1})
        self.assertIsNotNone(database.get_prediction_by_id(asha_pred, asha))
        self.assertIsNone(database.get_prediction_by_id(asha_pred, bob))     # not Bob's record

    def test_admin_search_treats_wildcards_as_plain_text(self):
        self.make_user("Per_cent 100%", "odd@x.com")
        self.make_user("Bob Shah", "bob@x.com")
        self.assertEqual([c["full_name"] for c in database.search_customers("%")], ["Per_cent 100%"])
        self.assertEqual([c["full_name"] for c in database.search_customers("_")], ["Per_cent 100%"])
        self.assertEqual(len(database.search_customers("")), 2)

    def test_admin_queries_never_return_password_hashes(self):
        user_id = self.make_user("Asha", "asha@example.com")
        database.save_prediction(user_id, GOOD_INPUTS, 1, 0.8)
        for rows in (database.search_customers(""), database.get_all_predictions()):
            for row in rows:
                self.assertFalse([key for key in row if "hash" in key], row)

    def test_admin_statistics(self):
        asha = self.make_user("Asha", "a@x.com")
        for status, probability in [(1, .8), (0, .2), (1, .7)]:
            database.save_prediction(asha, GOOD_INPUTS, status, probability)
        self.assertEqual(database.get_admin_summary(),
                        {"customers": 1, "predictions": 3, "approved": 2, "rejected": 1})
        self.assertEqual(len(database.get_all_predictions(status=1)), 2)
        self.assertEqual(sum(d["total"] for d in database.get_predictions_per_day(30)), 3)


# -------------------------------------------------------- customer accounts
class CustomerAuthTests(BaseTestCase):
    def test_register_login_logout(self):
        self.assertTrue(self.register_asha()[0])
        self.assertFalse(auth.is_customer_logged_in())
        self.assertTrue(auth.login_customer("ASHA@example.com", "Secret123")[0])
        self.assertTrue(auth.is_customer_logged_in())
        auth.logout()
        self.assertFalse(auth.is_logged_in())

    def test_password_is_stored_as_hash_and_phone_is_cleaned(self):
        auth.register_customer("Asha Patil", "asha@example.com", "+91 98765-43210",
                            "Secret123", "Secret123")
        user = database.get_user_by_email("asha@example.com")
        self.assertNotIn("Secret123", user["password_hash"])
        self.assertTrue(user["password_hash"].startswith("pbkdf2_sha256$"))
        self.assertEqual(user["phone"], "9876543210")

    def test_duplicate_registration_is_refused(self):
        self.register_asha()
        success, messages = self.register_asha()
        self.assertFalse(success)
        self.assertIn("already registered", messages[0])

    def test_wrong_password_and_unknown_email_get_the_same_message(self):
        self.register_asha()
        wrong = auth.login_customer("asha@example.com", "WrongPass1")
        unknown = auth.login_customer("nobody@example.com", "Secret123")
        self.assertEqual(wrong, unknown)
        self.assertFalse(auth.is_customer_logged_in())

    def test_update_profile(self):
        self.register_asha()
        user_id = database.get_user_by_email("asha@example.com")["id"]
        self.assertFalse(auth.update_profile(user_id, "A", "123")[0])
        self.assertTrue(auth.update_profile(user_id, "Asha P. Patil", "98765 00000")[0])
        self.assertEqual(database.get_user_by_id(user_id)["phone"], "9876500000")
        self.assertEqual(auth.st.session_state["user_name"], "Asha P. Patil")

    def test_change_password_rules(self):
        self.register_asha()
        uid = database.get_user_by_email("asha@example.com")["id"]
        self.assertFalse(auth.change_password(uid, "wrong", "NewPass123", "NewPass123")[0])
        self.assertFalse(auth.change_password(uid, "Secret123", "short", "short")[0])
        self.assertFalse(auth.change_password(uid, "Secret123", "NewPass123", "Other1234")[0])
        self.assertFalse(auth.change_password(uid, "Secret123", "Secret123", "Secret123")[0])
        self.assertTrue(auth.change_password(uid, "Secret123", "NewPass123", "NewPass123")[0])
        self.assertFalse(auth.login_customer("asha@example.com", "Secret123")[0])
        self.assertTrue(auth.login_customer("asha@example.com", "NewPass123")[0])


# -------------------------------------------------------------------- admins
class AdminAuthTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        database.create_admin("mainadmin", auth.hash_password("Strong12345"))

    def test_admin_login_and_role_separation(self):
        self.assertTrue(auth.login_admin("MainAdmin", "Strong12345")[0])
        self.assertTrue(auth.is_admin_logged_in())
        self.assertFalse(auth.is_customer_logged_in())
        self.assertIsNone(auth.st.session_state["user_id"])
        self.assertTrue(auth.require_admin())

    def test_customer_cannot_use_admin_pages(self):
        self.register_asha()
        auth.login_customer("asha@example.com", "Secret123")
        self.assertFalse(auth.is_admin_logged_in())
        self.assertFalse(auth.require_admin())
        auth.st.error.assert_called_once()

    def test_customer_credentials_do_not_work_as_admin(self):
        self.register_asha()
        self.assertFalse(auth.login_admin("asha@example.com", "Secret123")[0])
        self.assertFalse(auth.login_admin("mainadmin", "WrongPass123")[0])
        self.assertFalse(auth.is_admin_logged_in())

    def test_logged_out_user_is_not_admin(self):
        self.assertFalse(auth.require_admin())


# ------------------------------------------------------------------- lockout
class LockoutTests(BaseTestCase):
    def test_account_locks_after_too_many_failures(self):
        self.register_asha()
        for _ in range(auth.MAX_FAILED_ATTEMPTS):
            self.assertEqual(auth.login_customer("asha@example.com", "WrongPass1")[1],
                            "Invalid email or password.")
        success, message = auth.login_customer("asha@example.com", "Secret123")   # correct now
        self.assertFalse(success)
        self.assertIn("Too many failed attempts", message)

    def test_lock_ends_after_the_waiting_time(self):
        self.register_asha()
        with mock.patch("auth.time.time", return_value=1000.0):
            for _ in range(auth.MAX_FAILED_ATTEMPTS):
                auth.login_customer("asha@example.com", "WrongPass1")
        with mock.patch("auth.time.time", return_value=1000.0 + auth.LOCKOUT_SECONDS + 1):
            self.assertTrue(auth.login_customer("asha@example.com", "Secret123")[0])

    def test_success_resets_the_counter(self):
        self.register_asha()
        for _ in range(auth.MAX_FAILED_ATTEMPTS - 1):
            auth.login_customer("asha@example.com", "WrongPass1")
        self.assertTrue(auth.login_customer("asha@example.com", "Secret123")[0])
        auth.logout()
        for _ in range(auth.MAX_FAILED_ATTEMPTS - 1):
            auth.login_customer("asha@example.com", "WrongPass1")
        self.assertTrue(auth.login_customer("asha@example.com", "Secret123")[0])

    def test_lock_is_per_account(self):
        self.register_asha()
        auth.register_customer("Bob Shah", "bob@example.com", "9123456789", "Secret123", "Secret123")
        for _ in range(auth.MAX_FAILED_ATTEMPTS):
            auth.login_customer("asha@example.com", "WrongPass1")
        self.assertTrue(auth.login_customer("bob@example.com", "Secret123")[0])

    def test_admin_login_is_protected_too(self):
        database.create_admin("mainadmin", auth.hash_password("Strong12345"))
        for _ in range(auth.MAX_FAILED_ATTEMPTS):
            auth.login_admin("mainadmin", "WrongPass123")
        success, message = auth.login_admin("mainadmin", "Strong12345")
        self.assertFalse(success)
        self.assertIn("Too many failed attempts", message)


# --------------------------------------------------------------------- model
@unittest.skipUnless(helpers.MODEL_PATH.exists(), "Run 'python train_model.py' first")
class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = helpers.load_model()

    def test_prediction_format(self):
        status, probability = helpers.predict_claim(self.model, GOOD_INPUTS)
        self.assertIn(status, (0, 1))
        self.assertTrue(0.0 <= probability <= 1.0)

    def test_safe_driver_scores_higher_than_risky_driver(self):
        safe = dict(GOOD_INPUTS, age=50, driving_experience=25)
        risky = dict(GOOD_INPUTS, age=24, driving_experience=2, accident_history=3,
                    traffic_violations=4, previous_claims=3, car_type="Sports")
        self.assertGreater(helpers.predict_claim(self.model, safe)[1],
                        helpers.predict_claim(self.model, risky)[1])

    def test_missing_and_corrupt_model_files_give_safe_errors(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(helpers.ModelError):
                helpers.load_model(Path(folder) / "missing.joblib")
            corrupt = Path(folder) / "corrupt.joblib"
            corrupt.write_text("garbage")
            with self.assertRaises(helpers.ModelError):
                helpers.load_model(corrupt)


if __name__ == "__main__":
    unittest.main()