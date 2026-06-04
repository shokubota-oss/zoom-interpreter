import anthropic

from .detector import detect_language

SYSTEM_PROMPT = """You are a professional simultaneous interpreter for business meetings.
You translate between Japanese and English, preserving the speaker's tone and business context.
Rules:
- Output ONLY the translated text, no explanations or prefixes
- Maintain technical terminology consistency throughout the meeting
- Keep translations concise and natural
- For proper nouns (company names, product names), keep originals in parentheses if needed
- Preserve numbers, dates, and code snippets as-is
"""


class TranslationClient:
    def __init__(self, api_key: str, model: str = "claude-sonnet-4-6"):
        self.client = anthropic.AsyncAnthropic(api_key=api_key)
        self.model = model

    async def translate(self, text: str, speaker: str) -> tuple[str, str]:
        """翻訳を実行し、(translated_text, source_language) を返す。"""
        src_lang = detect_language(text)
        tgt_lang = "en" if src_lang == "ja" else "ja"
        direction = (
            "Japanese to English" if src_lang == "ja" else "English to Japanese"
        )

        response = await self.client.messages.create(
            model=self.model,
            max_tokens=512,
            system=[
                {
                    "type": "text",
                    "text": SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},  # Prompt Cache
                }
            ],
            messages=[
                {
                    "role": "user",
                    "content": f"Translate ({direction}). Speaker: {speaker}\n\nText: {text}",
                }
            ],
        )
        translated = response.content[0].text.strip()
        return translated, src_lang
