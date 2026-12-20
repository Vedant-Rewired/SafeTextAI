import re

def clean_text(text):
    """
    Cleans a raw SMS/message string for machine learning.
    """
    if not isinstance(text, str):
        return ""

    # 1. Convert to lowercase
    text = text.lower()

    # 2. Replace URLs with a standard token
    text = re.sub(r'https?://\S+|www\.\S+|bit\.ly/\S+|tinyurl\.com/\S+', ' urltoken ', text)

    # 3. Replace long phone numbers (10+ digits) with a token
    text = re.sub(r'\b\d{10,12}\b', ' phonetoken ', text)

    # 4. Keep only letters, numbers, and spaces (remove messy punctuation)
    text = re.sub(r'[^a-z0-9\s]', ' ', text)

    # 5. Remove extra spaces
    text = re.sub(r'\s+', ' ', text).strip()

    return text


if __name__ == "__main__":
    # Quick test to see how clean_text works
    sample = "URGENT! Your HDFC A/C is blocked. Click http://fake-hdfc.xyz or call 9876543210!"
    print("Original:", sample)
    print("Cleaned :", clean_text(sample))