"""
Train a loan approval prediction model on synthetic data.
Run: python models/train_model.py
"""

import os
import sys
import numpy as np
import pandas as pd
import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.metrics import accuracy_score, classification_report

# Ensure project root on path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

RANDOM_STATE = 42
N_SAMPLES = 1000
MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'model.pkl')


def generate_data(n: int) -> pd.DataFrame:
    np.random.seed(RANDOM_STATE)
    age = np.random.randint(21, 65, n)
    income = np.random.randint(20000, 150000, n)
    loan_amount = np.random.randint(5000, 100000, n)
    credit_score = np.random.randint(300, 850, n)
    employment_years = np.random.randint(0, 30, n)

    # Deterministic approval rule
    approved = (
        (credit_score > 620) &
        (income > loan_amount * 0.3) &
        (employment_years >= 1) &
        (age >= 23)
    ).astype(int)

    # Add noise
    flip_idx = np.random.choice(n, size=int(n * 0.05), replace=False)
    approved[flip_idx] = 1 - approved[flip_idx]

    return pd.DataFrame({
        'age': age,
        'income': income,
        'loan_amount': loan_amount,
        'credit_score': credit_score,
        'employment_years': employment_years,
        'approved': approved
    })


def train():
    print("[*] Generating synthetic dataset...")
    df = generate_data(N_SAMPLES)

    X = df.drop('approved', axis=1)
    y = df['approved']

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=RANDOM_STATE, stratify=y
    )

    pipeline = Pipeline([
        ('scaler', StandardScaler()),
        ('clf', RandomForestClassifier(
            n_estimators=100,
            max_depth=6,
            random_state=RANDOM_STATE
        ))
    ])

    print("[*] Training RandomForest model...")
    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)

    print(f"[+] Test Accuracy: {accuracy:.4f}")
    print(classification_report(y_test, y_pred, target_names=['Denied', 'Approved']))

    # Save model bundle
    model_bundle = {
        'pipeline': pipeline,
        'feature_names': list(X.columns),
        'accuracy': round(accuracy * 100, 2),
        'n_samples': N_SAMPLES
    }

    joblib.dump(model_bundle, MODEL_PATH)
    print(f"[+] Model saved to: {MODEL_PATH}")
    return model_bundle


if __name__ == '__main__':
    train()
