import os
import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC

from preprocess import clean_text

DATASET_PATH = os.path.join("dataset", "messages.csv")
MODEL_DIR = "model"
MODEL_PATH = os.path.join(MODEL_DIR, "spam_model.pkl")
VECTORIZER_PATH = os.path.join(MODEL_DIR, "tfidf_vectorizer.pkl")


def train_and_save_model():
    # 1. Load dataset
    if not os.path.exists(DATASET_PATH):
        raise FileNotFoundError(f"Dataset not found at {DATASET_PATH}")

    df = pd.read_csv(DATASET_PATH)
    df = df.dropna(subset=["message", "category"]).drop_duplicates()

    # 2. Clean all messages using preprocess.py
    df["cleaned_message"] = df["message"].apply(clean_text)

    X = df["cleaned_message"]
    y = df["category"].str.strip()

    print(f"Loaded {len(df)} messages across categories:")
    print(y.value_counts().to_string())
    print("-" * 45)

    # 3. Split into training (80%) and testing (20%) sets
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    # 4. Convert text to TF-IDF numerical features
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), max_features=5000)
    X_train_tfidf = vectorizer.fit_transform(X_train)
    X_test_tfidf = vectorizer.transform(X_test)

    # 5. Compare 3 ML models (as planned in the project poster)
    models = {
        "Naive Bayes": MultinomialNB(),
        "Logistic Regression": LogisticRegression(max_iter=1000, random_state=42),
        "Linear SVM": LinearSVC(random_state=42),
    }

    best_model_name = "Logistic Regression"
    best_model = None

    print("Model Comparison:")
    for name, model in models.items():
        model.fit(X_train_tfidf, y_train)
        preds = model.predict(X_test_tfidf)
        acc = accuracy_score(y_test, preds)
        print(f"  {name:20s} -> Accuracy: {acc * 100:.2f}%")

        if name == best_model_name:
            best_model = model

    print("-" * 45)
    print(f"Selected Final Model: {best_model_name}")
    final_preds = best_model.predict(X_test_tfidf)
    print(classification_report(y_test, final_preds, zero_division=0))

    # 6. Save model and vectorizer inside model/ folder
    os.makedirs(MODEL_DIR, exist_ok=True)
    joblib.dump(best_model, MODEL_PATH)
    joblib.dump(vectorizer, VECTORIZER_PATH)

    print(f"Saved model to      : {MODEL_PATH}")
    print(f"Saved vectorizer to : {VECTORIZER_PATH}")


if __name__ == "__main__":
    train_and_save_model()