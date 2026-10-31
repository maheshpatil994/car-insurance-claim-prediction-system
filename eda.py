"""
eda.py
Exploratory Data Analysis (EDA) for the Car Insurance Claim dataset.
Run with:  streamlit run eda.py
"""

import io

import pandas as pd
import streamlit as st

DATA_PATH = "dataset/car_insurance_claims.csv"

st.set_page_config(page_title="EDA - Car Insurance", layout="wide")


# ---------- Load data ----------
@st.cache_data
def load_data(path):
    """Read the CSV once and keep it in memory (cache) for speed."""
    return pd.read_csv(path)


try:
    df = load_data(DATA_PATH)
except FileNotFoundError:
    st.error("Dataset not found. Place 'car_insurance.csv' inside the 'dataset' folder.")
    st.stop()

st.title("Exploratory Data Analysis")
st.caption("Dataset: synthetic car insurance claims (educational use only)")

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    ["Overview", "Data Quality", "Categorical & Target", "Group Analysis", "Summary"]
)

# ---------- Tab 1: Overview ----------
with tab1:
    st.subheader("1. First five records - head()")
    st.dataframe(df.head(), use_container_width=True)

    st.subheader("2. Dataset size - shape")
    rows, cols = df.shape
    c1, c2 = st.columns(2)
    c1.metric("Rows", f"{rows:,}")
    c2.metric("Columns", cols)

    st.subheader("3. Column names - columns")
    st.write(list(df.columns))

    st.subheader("4. Data types - info()")
    buffer = io.StringIO()
    df.info(buf=buffer)  # info() prints text, so we capture it in a buffer
    st.text(buffer.getvalue())

    st.subheader("5. Statistical summary - describe()")
    st.dataframe(df.describe().T, use_container_width=True)

# ---------- Tab 2: Data quality ----------
with tab2:
    st.subheader("6. Missing values - isnull().sum()")
    missing = df.isnull().sum()
    st.dataframe(missing.rename("missing_count"), use_container_width=True)
    if missing.sum() == 0:
        st.success("No missing values found.")
    else:
        st.warning("Missing values found.")

    st.subheader("7. Duplicate records - duplicated().sum()")
    dup_count = int(df.duplicated().sum())
    st.metric("Duplicate rows", dup_count)
    if dup_count == 0:
        st.success("No duplicate records found.")

    st.subheader("Outlier check: claim_amount")
    st.write(
        "Most claims are small, but a few are very large. "
        "Random Forest is not sensitive to outliers, so we keep them."
    )
    c1, c2, c3 = st.columns(3)
    c1.metric("Median claim", f"{df['claim_amount'].median():,.0f}")
    c2.metric("Maximum claim", f"{df['claim_amount'].max():,.0f}")
    c3.metric("Claims above 200,000", int((df["claim_amount"] > 200000).sum()))

# ---------- Tab 3: Categorical & target ----------
with tab3:
    st.subheader("8. Car type counts - value_counts()")
    car_counts = df["car_type"].value_counts()
    left, right = st.columns(2)
    left.dataframe(car_counts.rename("count"), use_container_width=True)
    right.bar_chart(car_counts)

    st.subheader("9. Claim status distribution (target variable)")
    status_counts = df["claim_status"].value_counts().sort_index()
    status_counts.index = ["Rejected (0)", "Approved (1)"]
    total = len(df)

    c1, c2, c3 = st.columns(3)
    c1.metric("Total records", f"{total:,}")
    c2.metric("Approved", f"{status_counts['Approved (1)']:,}",
            f"{status_counts['Approved (1)'] / total:.1%}", delta_color="off")
    c3.metric("Rejected", f"{status_counts['Rejected (0)']:,}",
            f"{status_counts['Rejected (0)'] / total:.1%}", delta_color="off")
    st.bar_chart(status_counts)
    st.info("The classes are fairly balanced (45% / 55%), so accuracy is a meaningful metric.")

# ---------- Tab 4: Group analysis ----------
with tab4:
    st.subheader("10. Average values by claim status - groupby()")
    by_status = df.groupby("claim_status").mean(numeric_only=True).T
    by_status.columns = ["Rejected (0)", "Approved (1)"]
    st.dataframe(by_status, use_container_width=True)
    st.write(
        "Approved claims tend to have fewer accidents, violations and previous claims, "
        "and more driving experience."
    )

    st.subheader("Approval rate by car type")
    # Mean of a 0/1 column = percentage of 1s = approval rate
    rate_car = df.groupby("car_type")["claim_status"].mean().sort_values(ascending=False)
    st.bar_chart(rate_car)

    st.subheader("Approval rate by number of accidents")
    rate_acc = df.groupby("accident_history")["claim_status"].agg(["mean", "count"])
    rate_acc.columns = ["approval_rate", "records"]
    st.line_chart(rate_acc["approval_rate"])
    st.dataframe(rate_acc, use_container_width=True)

    st.subheader("Approval rate by age group")
    age_group = pd.cut(
        df["age"],
        bins=[17, 25, 35, 45, 55, 65, 75],
        labels=["18-25", "26-35", "36-45", "46-55", "56-65", "66-75"],
    )
    rate_age = df.groupby(age_group, observed=True)["claim_status"].mean()
    st.line_chart(rate_age)

    st.subheader("Correlation with claim status")
    corr = df.corr(numeric_only=True)["claim_status"].drop("claim_status")
    st.bar_chart(corr.sort_values())

# ---------- Tab 5: Summary ----------
with tab5:
    st.subheader("EDA Findings")
    st.markdown(
        """
- The dataset has **5,000 rows and 8 columns**, with **no missing values** and **no duplicates**.
- **Six** columns are numeric and **one** (`car_type`) is categorical, so it needs encoding.
- The target `claim_status` is fairly balanced: **45% approved, 55% rejected**.
- Accidents, traffic violations and previous claims are linked with **rejection**.
- Driving experience is linked with **approval**.
- **Sports** cars have a clearly lower approval rate than other car types.
- `claim_amount` has a few extreme outliers, which Random Forest can handle.
- The data is **synthetic**: findings describe this dataset, not real insurers.
        """
    )