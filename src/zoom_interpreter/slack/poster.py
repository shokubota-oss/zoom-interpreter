import asyncio
import logging
import time

import httpx

from .formatter import format_meeting_header, format_message

logger = logging.getLogger(__name__)

SLACK_API = "https://slack.com/api/chat.postMessage"


class TokenBucket:
    """Slack Tier 3 (chat.postMessage): 50 req/min。安全マージン80%で40req/min。"""

    def __init__(self, rate: float, capacity: float) -> None:
        self.rate = rate
        self.capacity = capacity
        self._tokens = capacity
        self._last = time.monotonic()

    async def acquire(self) -> None:
        while True:
            now = time.monotonic()
            elapsed = now - self._last
            self._tokens = min(self.capacity, self._tokens + elapsed * self.rate)
            self._last = now
            if self._tokens >= 1.0:
                self._tokens -= 1.0
                return
            wait = (1.0 - self._tokens) / self.rate
            await asyncio.sleep(wait)


class SlackPoster:
    def __init__(self, bot_token: str, channel_id: str) -> None:
        self.channel = channel_id
        self._bucket = TokenBucket(rate=40 / 60, capacity=5.0)
        self._client = httpx.AsyncClient(
            headers={"Authorization": f"Bearer {bot_token}"},
            timeout=10.0,
        )
        # meeting_id → スレッドの ts（会議ごとにスレッド化）
        self._threads: dict[str, str] = {}

    async def post(self, utterance, translated: str, src_lang: str) -> None:
        text = format_message(utterance.speaker, translated, src_lang)
        thread_ts = await self._ensure_thread(utterance.meeting_id)

        await self._bucket.acquire()
        payload = {
            "channel": self.channel,
            "text": text,
            "thread_ts": thread_ts,
            "unfurl_links": False,
        }
        await self._send(payload)

    async def _ensure_thread(self, meeting_id: str) -> str:
        """会議の最初の発言時にスレッドを作成し、ts を記録して返す。"""
        if meeting_id in self._threads:
            return self._threads[meeting_id]

        await self._bucket.acquire()
        payload = {
            "channel": self.channel,
            "text": format_meeting_header(meeting_id),
            "unfurl_links": False,
        }
        data = await self._send(payload)
        ts = data.get("ts", "")
        self._threads[meeting_id] = ts
        return ts

    async def _send(self, payload: dict) -> dict:
        try:
            resp = await self._client.post(SLACK_API, json=payload)
            data = resp.json()
            if not data.get("ok"):
                logger.error("Slack API error: %s", data.get("error"))
            return data
        except Exception as e:
            logger.error("Slack request failed: %s", e)
            return {}

    async def aclose(self) -> None:
        await self._client.aclose()
