# Car Insurance Claim Prediction System
# Author: Mahesh Jagtap

A machine learning web application that predicts whether a car insurance claim will be **Approved** or **Rejected**, built with Python, Streamlit, Scikit-learn and SQLite.

> **Educational project.** The model is trained on a **synthetic** dataset. Its predictions are **not** real insurance-company decisions and must not be treated as proof of real-world accuracy or as a guarantee of claim settlement.

---

## 1. Introduction

The application has two kinds of users:

- **Customers** register, log in, enter car insurance details and receive a claim prediction with a probability. Every prediction is saved in a personal history.
- **Company admins** log in through a separate admin login and monitor customers, predictions and overall statistics.

The project covers the full workflow of a small data application: exploratory data analysis, model training and evaluation, a persistent database, authentication with role-based access, a multi-page dashboard and automated tests.

## 2. Objectives

- Build a Random Forest classifier and evaluate it honestly, without inflating the results.
- Save the trained preprocessing + model pipeline once, and load it for predictions (no retraining inside the app).
- Store users, admins and predictions in SQLite with proper keys and constraints.
- Implement secure password handling, role-based access and customer data isolation.
- Keep the code modular, readable and tested.

## 3. Main Features

**Customer**
- Registration and login with validation (password confirmation, duplicate-email check)
- Personal dashboard: total, approved and rejected predictions, charts, recent records
- Prediction page with input validation, a green *CLAIM APPROVED* / red *CLAIM REJECTED* result, approval and rejection probability, and timestamp
- Prediction history with an Approved / Rejected filter and a full-detail view
- Profile page: update name and phone, change password (current password required), log out

**Admin**
- Separate admin login (no public admin registration)
- Overview metrics: customers, predictions, approved, rejected, approval and rejection percentage
- Customer management: list, search by name or email, registration details, per-customer prediction records
- Prediction management: all predictions with status filter and customer search
- Analytics: predictions per day, predictions by car type, customer activity summary

## 4. Technologies Used

| Technology | Purpose |
|---|---|
| Python | Main language |
| Streamlit | Web interface |
| Pandas | Data handling and EDA |
| NumPy | Numerical operations (also a dependency of Pandas and Scikit-learn) |
| Scikit-learn | Preprocessing pipeline and Random Forest |
| SQLite | Database (built into Python) |
| Joblib | Saving and loading the trained model |

No web framework such as Flask or Django, and no plotting library such as Matplotlib, is used. Charts are Streamlit's built-in charts.

## 5. Dataset Description

- **File:** `dataset/car_insurance_claims.csv`
- **Records:** 5,000 | **Columns:** 8 | **Missing values:** 0 | **Duplicate rows:** 0

| Column | Description |
|---|---|
| `age` | Customer's age (18 to 75) |
| `driving_experience` | Years of driving experience (0 to 50) |
| `accident_history` | Number of previous accidents (0 to 5) |
| `car_type` | Hatchback, Sedan, SUV or Sports |
| `traffic_violations` | Number of traffic violations (0 to 6) |
| `previous_claims` | Number of previous insurance claims (0 to 6) |
| `claim_amount` | Requested claim amount (about 3,500 to 605,000) |
| `claim_status` | **Target:** 1 = Approved, 0 = Rejected |

**Target distribution:** 2,250 approved (45%) and 2,750 rejected (55%).

Observations from the exploratory analysis (`eda.py`):

- Approval falls as accidents, traffic violations and previous claims rise. It rises slightly with age and driving experience.
- Sports cars have a clearly lower approval rate than the other car types.
- `claim_amount` has a few extreme values; they are kept because Random Forest is not sensitive to outliers.
- In every record, driving experience is at most `age - 18`. The prediction form enforces the same rule.

## 6. Dataset Limitations

- The dataset is **synthetic**. It does not contain real insurance-company decisions. The model learns the rules used to generate the data, not how real insurers decide.
- Model performance on this data **must not** be presented as real-world insurance accuracy.
- The model has only seen values inside the ranges above, so the app rejects inputs outside them.
- The currency of `claim_amount` is not specified in the dataset, so amounts are shown without a currency symbol.

## 7. Machine Learning Algorithm

**Random Forest Classifier.** A decision tree asks a series of yes/no questions about a customer (for example, "more than one accident?"). One tree tends to memorise its training data. A Random Forest trains many different trees on random samples of the data and lets them vote. The share of trees voting "approved" is the approval probability shown in the app.

**Pipeline** (`train_model.py`, `utils/preprocessing.py`):

1. Separate features (X) and target (y).
2. Split 80:20 with `stratify=y` and `random_state=42` (4,000 training rows, 1,000 test rows).
3. `ColumnTransformer`: `OneHotEncoder(handle_unknown="ignore")` for `car_type`; the six numeric columns pass through unchanged (Random Forest needs no scaling).
4. `RandomForestClassifier(n_estimators=200, min_samples_leaf=5, random_state=42)`.
5. The whole pipeline is fitted on the training data only (no data leakage) and saved with Joblib.

Hyperparameters were chosen as sensible defaults and were **not** tuned on the test set.

## 8. Model Evaluation

Results on the 1,000 held-out test rows:

| Metric | Value |
|---|---|
| Accuracy | 0.682 |
| Precision (Approved) | 0.665 |
| Recall (Approved) | 0.591 |
| F1-score (Approved) | 0.626 |

Confusion matrix (rows = actual, columns = predicted):

|  | Predicted Rejected | Predicted Approved |
|---|---|---|
| **Actual Rejected** | 416 | 134 |
| **Actual Approved** | 184 | 266 |

How to read these results honestly:

- Always predicting "Rejected" would score 55%, so about 68% is better than guessing, but it is a **moderate** result. No attempt was made to inflate it.
- Training accuracy is about 0.83 against 0.68 on test data. The model fits its training data better than new data (mild overfitting), so the test figure is the one to trust.
- With only 1,000 test rows, the true accuracy could differ by a few percentage points.
- These numbers describe performance on **synthetic** data only.

Re-running `python train_model.py` prints the same metrics. Small differences are possible with other library versions.

## 9. Project Folder Structure

```
car_insurance_prediction/
├── app.py                  # Streamlit entry point: navigation and public pages
├── auth.py                 # Password hashing, login, sessions, roles, lockout
├── database.py             # All SQLite code (tables and queries)
├── train_model.py          # Trains, evaluates and saves the model
├── create_admin.py         # One-time script to create an admin account
├── eda.py                  # Exploratory data analysis page
├── requirements.txt
├── README.md
├── .gitignore
│
├── .streamlit/
│   └── config.toml         # Blue / white / grey theme
├── dataset/
│   └── car_insurance_claims.csv
├── models/
│   └── insurance_model.joblib      # created by train_model.py
├── database/
│   └── insurance.db                # created automatically
├── views/                  # One file per page
│   ├── customer_dashboard.py
│   ├── prediction.py
│   ├── history.py
│   ├── profile.py
│   └── admin_dashboard.py
├── utils/
│   ├── preprocessing.py    # Column names, split, preprocessing pipeline
│   ├── validation.py       # Input validation rules
│   └── helpers.py          # Model loading and prediction
└── tests/
    └── test_project.py     # Automated tests
```

The page folder is named `views/` instead of Streamlit's automatic `pages/` on purpose: `pages/` would add every file to the sidebar menu and bypass the role-based navigation.

## 10. Installation

**Requirements:** Python 3 and Git. The project was developed and tested on Windows with Python 3.14. Other recent Python 3 versions are likely to work but were not tested.

```bash
git clone https://github.com/<maheshpatil994>/car_insurance_prediction.git
cd car_insurance_prediction
```

## 11. Virtual Environment Setup (Windows PowerShell)

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

If PowerShell blocks the activation script, run this once and try again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## 12. Database Initialization

The database and its three tables (`users`, `admins`, `predictions`) are created **automatically** the first time the app starts. To create them manually:

```bash
python database.py
```

The file `database/insurance.db` contains personal data and is excluded from Git.

## 13. Model Training

```bash
python train_model.py
```

This trains the pipeline, prints the evaluation metrics and saves `models/insurance_model.joblib`. The model file is excluded from Git because a saved model only loads reliably with the same Scikit-learn version it was trained with. If you change library versions, run this command again.

## 14. Running the Application

```bash
streamlit run app.py
```

Open `http://localhost:8501` in your browser. To explore the dataset:

```bash
streamlit run eda.py
```

Use `streamlit run` for the app and EDA page. Do not start them with the play button of your editor.

## 15. Admin Setup

There is no public admin registration. Create the first admin from the terminal:

```bash
python create_admin.py
```

You are asked for a username and a password (typed hidden). The password must have at least 10 characters, with a letter and a number. It is never saved in any file; only a salted hash is stored. Afterwards, use **Admin Login** in the app.

## 16. Testing

```bash
python -m unittest tests.test_project -v
```

The tests use a temporary database, so your real data is never touched. They cover validation, password hashing, database constraints and customer data isolation, registration and login, role separation, login lockout and the saved model.

## 17. Security Summary

**Implemented**
- Passwords are hashed with PBKDF2-HMAC-SHA256 (600,000 iterations, random salt per user) and compared in constant time. Plain-text passwords are never stored.
- Parameterized SQL queries everywhere (no string-built SQL), including search with escaped wildcards.
- Foreign keys enabled on every connection; `CHECK` constraints on car type and prediction status.
- Role-based access: customer and admin sessions never mix, and every admin page and operation checks the role again.
- Customer data isolation: a customer's `user_id` comes from the session, and every query filters by it.
- Admin queries never select password hashes.
- Login lockout: 5 failed attempts lock an account for 5 minutes (customers and admins).
- Generic error messages for users; details go to the terminal log only.
- Customer-typed text is shown in tables (not Markdown), and the email format rejects Markdown characters.

**Not implemented (known limitations)**
- Sessions are lost when the browser page is refreshed (a Streamlit behaviour); there is no idle timeout.
- The lockout counter is kept in memory, so it resets when the server restarts. It also means someone could lock another person's account for a few minutes.
- No two-factor authentication, email verification or forgot-password flow.
- No audit log of admin actions.

## 18. Screenshots

Add your own screenshots to `docs/screenshots/` and uncomment the lines below.


| Home | Customer Dashboard |
|---|---|
| ![Home](docs/screenshots/home.png) | ![Dashboard](docs/screenshots/dashboard.png) |

| Prediction Result | Prediction History |
|---|---|
| ![Prediction](docs/screenshots/prediction.png) | ![History](docs/screenshots/history.png) |

| Admin Overview | Admin Analytics |
|---|---|
| ![Admin overview](docs/screenshots/admin_overview.png) | ![Admin analytics](docs/screenshots/admin_analytics.png) |

## 19. Future Improvements

- Store the login-attempt counter in the database and add an idle session timeout.
- Two-factor authentication, email verification and password reset.
- An audit log for admin actions.
- Evaluate more models and use cross-validation for a more stable performance estimate.
- Replace the synthetic dataset with properly sourced real data, if available, and re-evaluate.
- Export reports (CSV or PDF) for admins.
- Deploy to a hosting service with a production database.

## Disclaimer

This project is for learning and portfolio purposes. Predictions come from a model trained on synthetic data and are not real insurance decisions.
