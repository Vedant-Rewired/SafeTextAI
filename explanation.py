def generate_explanation(analysis_result):
    """
    Turns raw analysis data from risk_engine.py into human-readable
    reasons and a clear safety recommendation.
    """
    reasons = []
    sender_check = analysis_result.get("sender_check", {})
    signals = analysis_result.get("signals", {})
    category = analysis_result.get("category", "Safe")
    risk_level = analysis_result.get("risk_level", "Low")

    # 1. Sender verification reasons
    sender_status = sender_check.get("status")
    if sender_status == "VERIFIED_OFFICIAL":
        reasons.append(sender_check.get("reason"))
    elif sender_status == "UNAUTHORIZED_SPOOF":
        reasons.append(sender_check.get("reason"))
    elif sender_status == "MISSING_SENDER":
        reasons.append("Bank-related keywords detected, but no Sender ID was entered to verify authenticity.")

    # 2. URL reasons
    if signals.get("has_suspicious_url"):
        reasons.append("Contains a suspicious or shortened link commonly used in scams.")
    elif signals.get("urls"):
        reasons.append("Contains an external link asking you to visit a website.")

    # 3. Keyword reasons
    if signals.get("urgency_words"):
        words = ", ".join(signals["urgency_words"][:3])
        reasons.append(f"Uses urgent or threatening language ({words}).")

    if signals.get("financial_words"):
        words = ", ".join(signals["financial_words"][:3])
        reasons.append(f"Contains financial/reward terms ({words}).")

    if signals.get("credential_words"):
        words = ", ".join(signals["credential_words"][:3])
        reasons.append(f"Requests or references sensitive banking/credential details ({words}).")

    # 4. Fallback if no specific red flags were found
    if not reasons:
        if category == "Safe":
            reasons.append("No suspicious links, urgency tactics, or scam patterns were detected.")
        else:
            reasons.append(f"Language pattern resembles known {category.lower()} messages.")

    # 5. Safety Recommendation
    if sender_status == "VERIFIED_OFFICIAL" and risk_level == "Low":
        recommendation = "This appears to be a genuine official bank alert. Still, never share your OTP, PIN, or CVV with anyone."
    elif category in ("Fraud", "Phishing") or risk_level in ("High", "Critical"):
        recommendation = "Do NOT click any links, call back, or share personal/banking details. Block the sender and verify directly with the official app or branch."
    elif category == "Spam" or risk_level == "Moderate":
        recommendation = "Treat this message with caution. Avoid clicking promotional links and ignore unsolicited offers."
    else:
        recommendation = "This message appears safe, though it is always wise to verify unexpected requests independently."

    return {
        "reasons": reasons,
        "recommendation": recommendation,
    }