import csv
import os
import re
import sys


def resource_path(relative_path):
    """Finds bundled files both in VS Code and inside a PyInstaller .exe."""
    base_path = getattr(sys, "_MEIPASS", os.path.abspath("."))
    return os.path.join(base_path, relative_path)


SENDERS_CSV = resource_path(os.path.join("dataset", "official_senders.csv"))

# General words that suggest a message might be about banking/finance
GENERIC_BANK_KEYWORDS = [
    "bank", "a/c", "acct", "account", "kyc", "debit", "debited",
    "credit", "credited", "upi", "otp", "netbanking", "card blocked",
    "pan update", "yono", "ifsc", "neft", "imps"
]


def load_official_senders(csv_path=SENDERS_CSV):
    """
    Loads official bank sender codes and keywords from the CSV whitelist.
    Returns a dictionary keyed by sender_code.
    """
    senders = {}
    if not os.path.exists(csv_path):
        return senders

    with open(csv_path, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            code = row["sender_code"].strip().upper()
            bank_name = row["bank_name"].strip()
            keywords = [k.strip().lower() for k in row["keywords"].split("|") if k.strip()]
            senders[code] = {
                "bank_name": bank_name,
                "keywords": keywords
            }
    return senders


def extract_dlt_code(sender_id):
    """
    Extracts the 6-character core code from Indian DLT headers like:
    'AD-HDFCBK' -> 'HDFCBK'
    'VK-SBIINB-S' -> 'SBIINB' (handles optional TRAI suffix like -S/-T/-P)
    'HDFCBK' -> 'HDFCBK'
    """
    if not sender_id:
        return None

    s = sender_id.strip().upper()

    # Pattern 1: Standard XX-XXXXXX or XX-XXXXXX-S
    match = re.match(r"^[A-Z]{2}-([A-Z0-9]{6})(?:-[A-Z])?$", s)
    if match:
        return match.group(1)

    # Pattern 2: Direct 6-character code (e.g., HDFCBK)
    if re.match(r"^[A-Z0-9]{6}$", s):
        return s

    return None


def verify_sender(message, sender_id=""):
    """
    Checks whether a bank-related message comes from an official sender ID.
    Returns a dictionary with status, bank_name, and reason.
    """
    msg_lower = (message or "").lower()
    sender_clean = (sender_id or "").strip()
    senders_db = load_official_senders()

    # 1. Check if the message mentions a specific bank from our CSV
    mentioned_bank = None
    for code, info in senders_db.items():
        if any(kw in msg_lower for kw in info["keywords"]):
            mentioned_bank = info["bank_name"]
            break

    # 2. Check if it mentions general banking keywords
    is_bank_related = (mentioned_bank is not None) or any(
        kw in msg_lower for kw in GENERIC_BANK_KEYWORDS
    )

    if not is_bank_related:
        return {
            "status": "NOT_APPLICABLE",
            "bank_name": None,
            "is_official": None,
            "reason": "Message does not claim to be from a bank."
        }

    # 3. If it's bank-related but no Sender ID was entered
    if not sender_clean:
        return {
            "status": "MISSING_SENDER",
            "bank_name": mentioned_bank or "Unknown Bank",
            "is_official": None,
            "reason": "Message appears bank-related, but no Sender ID was provided for verification."
        }

    # 4. Extract DLT code and check against whitelist
    dlt_code = extract_dlt_code(sender_clean)
    if dlt_code and dlt_code in senders_db:
        verified_bank = senders_db[dlt_code]["bank_name"]
        return {
            "status": "VERIFIED_OFFICIAL",
            "bank_name": verified_bank,
            "is_official": True,
            "reason": f"Verified official sender ID ({sender_clean}) registered to {verified_bank}."
        }

    # 5. Otherwise, it's bank-related from an unofficial / personal / unknown ID
    is_phone_number = bool(re.match(r"^\+?\d[\d\s\-]{8,14}$", sender_clean))
    if is_phone_number:
        detail = f"Sender '{sender_clean}' looks like a personal phone number, not an official bank header."
    else:
        detail = f"Sender '{sender_clean}' is not in the official registered bank whitelist."

    return {
        "status": "UNAUTHORIZED_SPOOF",
        "bank_name": mentioned_bank or "Bank/Financial Institution",
        "is_official": False,
        "reason": f"Unauthorized/suspicious sender: {detail}"
    }