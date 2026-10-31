"""
train_model.py
Phases 4 and 5: train the Random Forest pipeline, evaluate it, and save it.

Run with:  python train_model.py
"""

from pathlib import Path

import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.pipeline import Pipeline

from utils.preprocessing import (
    RANDOM_STATE,
    build_preprocessor,
    load_dataset,
    split_data,
)

DATA_PATH = "dataset/car_insurance_claims.csv"
MODEL_PATH = Path("models/insurance_model.joblib")


def build_pipeline():
    """Preprocessing + Random Forest joined into ONE object."""
    classifier = RandomForestClassifier(
        n_estimators=200,         # number of decision trees in the forest
        min_samples_leaf=5,       # each leaf needs >= 5 rows (reduces overfitting)
        random_state=RANDOM_STATE,
        n_jobs=-1,                # use all CPU cores to train faster
    )

    return Pipeline(
        steps=[
            ("preprocessor", build_preprocessor()),
            ("classifier", classifier),
        ]
    )


def evaluate_model(pipeline, X_train, y_train, X_test, y_test):
    """Print all evaluation metrics. Test data was never seen during training."""
    y_pred = pipeline.predict(X_test)

    print("\n===== MODEL EVALUATION (on the 1,000 test rows) =====")
    print(f"Accuracy : {accuracy_score(y_test, y_pred):.3f}")
    print(f"Precision: {precision_score(y_test, y_pred):.3f}")
    print(f"Recall   : {recall_score(y_test, y_pred):.3f}")
    print(f"F1-score : {f1_score(y_test, y_pred):.3f}")

    # Confusion matrix: rows = actual, columns = predicted
    tn, fp, fn, tp = confusion_matrix(y_test, y_pred).ravel()
    print("\nConfusion Matrix:")
    print("                    Predicted Rejected   Predicted Approved")
    print(f"Actual Rejected     {tn:>18}   {fp:>18}")
    print(f"Actual Approved     {fn:>18}   {tp:>18}")

    print("\nClassification Report:")
    print(
        classification_report(
            y_test, y_pred, target_names=["Rejected (0)", "Approved (1)"]
        )
    )

    # Overfitting check: compare training accuracy with test accuracy
    train_acc = accuracy_score(y_train, pipeline.predict(X_train))
    test_acc = accuracy_score(y_test, y_pred)
    print(f"Training accuracy: {train_acc:.3f} | Test accuracy: {test_acc:.3f}")


def save_model(pipeline, path=MODEL_PATH):
    """Save the complete trained pipeline (preprocessing + model) with Joblib."""
    path.parent.mkdir(parents=True, exist_ok=True)   # create 'models' folder if missing
    joblib.dump(pipeline, path)
    print(f"\nModel saved to: {path}")


def main():
    X, y = load_dataset(DATA_PATH)
    X_train, X_test, y_train, y_test = split_data(X, y)
    print(f"Training rows: {len(X_train)} | Testing rows: {len(X_test)}")

    pipeline = build_pipeline()
    pipeline.fit(X_train, y_train)          # learn from TRAINING data only
    print("Model training completed.")

    evaluate_model(pipeline, X_train, y_train, X_test, y_test)
    save_model(pipeline)

    # Quick proof that the saved file works on its own
    loaded = joblib.load(MODEL_PATH)
    same = (loaded.predict(X_test) == pipeline.predict(X_test)).all()
    print(f"Reloaded model gives identical predictions: {same}")


if __name__ == "__main__":
    main()