def format_message(speaker: str, translated: str, src_lang: str) -> str:
    flag = "🇯🇵→🇬🇧" if src_lang == "ja" else "🇬🇧→🇯🇵"
    return f"[{flag}] *{speaker}*: {translated}"


def format_meeting_header(meeting_id: str) -> str:
    return f":zoom: Zoom ミーティング開始 (ID: `{meeting_id}`)"
