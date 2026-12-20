import os
import re
import sys
import joblib

from preprocess import clean_text
from sender_verifier import verify_sender


def resource_path(relative_path):
    """Finds bundled model files both in VS Code and inside a PyInstaller .exe."""
    base_path = getattr(sys, "_MEIPASS", os.path.abspath("."))
    return os.path.join(base_path, relative_path)


MODEL_PATH = resource_path(os.path.join("model", "spam_model.pkl"))
VECTORIZER_PATH = resource_path(os.path.join("model", "tfidf_vectorizer.pkl"))

# Rule-based keyword lists
URGENCY_WORDS = [
    "urgent", "immediately", "suspended", "blocked", "expire",
    "last chance", "24 hours", "disconnected", "warning", "act now"
]

FINANCIAL_WORDS = [
    "won", "winner", "prize", "lottery", "rs.", "rupees", "cashback",
    "refund", "reward", "free", "earn", "double your money", "processing fee"
]

CREDENTIAL_WORDS = [
    "otp", "pin", "cvv", "password", "kyc", "pan update",
    "card number", "bank details", "verify your account"
]

SUSPICIOUS_URL_PATTERNS = [
    r"bit\.ly", r"tinyurl\.com", r"\.xyz\b", r"\.top\b",
    r"\.click\b", r"http://\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}"
]


def load_ml_assets():
    if not os.path.exists(MODEL_PATH) or not os.path.exists(VECTORIZER_PATH):
        raise FileNotFoundError(
            "Model files not found. Please run 'python train_model.py' first."
        )
    model = joblib.load(MODEL_PATH)
    vectorizer = joblib.load(VECTORIZER_PATH)
    return model, vectorizer


def extract_rule_signals(message):
    """Scans the raw message for common scam/phishing red flags."""
    msg_lower = (message or "").lower()

    found_urls = re.findall(r"(https?://\S+|www\.\S+|bit\.ly/\S+|tinyurl\.com/\S+)", msg_lower)
    has_suspicious_url = any(re.search(pat, msg_lower) for pat in SUSPICIOUS_URL_PATTERNS)

    found_urgency = [w for w in URGENCY_WORDS if w in msg_lower]
    found_financial = [w for w in FINANCIAL_WORDS if w in msg_lower]
    found_credentials = [w for w in CREDENTIAL_WORDS if w in msg_lower]

    return {
        "urls": found_urls,
        "has_suspicious_url": has_suspicious_url,
        "urgency_words": found_urgency,
        "financial_words": found_financial,
        "credential_words": found_credentials,
    }


def get_risk_level(score):
    if score <= 25:
        return "Low"
    elif score <= 50:
        return "Moderate"
    elif score <= 75:
        return "High"
    return "Critical"


def analyze_message(message, sender_id=""):
    """
    Full analysis pipeline combining ML prediction, rule checks,
    and official bank sender verification.
    """
    model, vectorizer = load_ml_assets()
    cleaned = clean_text(message)
    X_vec = vectorizer.transform([cleaned])

    # 1. ML Prediction & Confidence
    predicted_category = model.predict(X_vec)[0]
    probabilities = model.predict_proba(X_vec)[0]
    class_probs = dict(zip(model.classes_, probabilities))
    confidence = round(float(class_probs.get(predicted_category, 0.0)) * 100, 1)

    # Base ML risk score based on non-Safe probability
    safe_prob = float(class_probs.get("Safe", 0.0))
    ml_risk_points = int(round((1.0 - safe_prob) * 65))

    # 2. Rule-Based Signals
    signals = extract_rule_signals(message)
    rule_points = 0

    if signals["has_suspicious_url"]:
        rule_points += 18
    elif signals["urls"]:
        rule_points += 10

    if signals["urgency_words"]:
        rule_points += 10
    if signals["financial_words"]:
        rule_points += 8
    if signals["credential_words"]:
        rule_points += 12

    # 3. Official Bank Sender Verification
    sender_info = verify_sender(message, sender_id)
    final_category = predicted_category
    score = ml_risk_points + rule_points

    if sender_info["status"] == "VERIFIED_OFFICIAL" and not signals["has_suspicious_url"]:
        score = min(score, 15)
        final_category = "Safe"
    elif sender_info["status"] == "UNAUTHORIZED_SPOOF":
        score += 40
        if final_category in ("Safe", "Spam"):
            final_category = "Phishing"
    elif sender_info["status"] == "MISSING_SENDER":
        score += 10

    final_score = max(0, min(100, int(score)))
    risk_level = get_risk_level(final_score)

    return {
        "message": message,
        "sender_id": sender_id.strip(),
        "category": final_category,
        "ml_prediction": predicted_category,
        "confidence": confidence,
        "risk_score": final_score,
        "risk_level": risk_level,
        "sender_check": sender_info,
        "signals": signals,
    }