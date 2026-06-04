import unicodedata


def detect_language(text: str) -> str:
    """日本語文字（ひらがな・カタカナ・漢字）の割合で ja/en を判定。閾値5%。"""
    stripped = text.replace(" ", "").replace("\n", "")
    if not stripped:
        return "en"

    ja_count = sum(
        1 for c in stripped
        if unicodedata.category(c) == "Lo" and ord(c) > 0x3000
    )
    ratio = ja_count / len(stripped)
    return "ja" if ratio >= 0.05 else "en"
