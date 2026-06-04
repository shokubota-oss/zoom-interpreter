import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Awaitable, Callable

logger = logging.getLogger(__name__)

TIMEOUT_SECS = 5.0


@dataclass
class Utterance:
    meeting_id: str
    speaker: str
    text: str
    is_final: bool
    timestamp: datetime = field(default_factory=datetime.now)


OnCompleteCallback = Callable[[Utterance], Awaitable[None]]


class UtteranceBuffer:
    """
    done=false の断片を保持し、done=true で確定した発言をコールバックに渡す。
    5秒タイムアウトで未確定の断片を強制確定させてロストを防ぐ。
    """

    def __init__(self, on_complete: OnCompleteCallback) -> None:
        self._buffer: dict[str, dict] = {}
        self._on_complete = on_complete
        self._lock = asyncio.Lock()

    async def feed(self, utterance: Utterance) -> None:
        key = f"{utterance.meeting_id}:{utterance.speaker}"
        async with self._lock:
            if utterance.is_final:
                self._buffer.pop(key, None)
                await self._on_complete(utterance)
            else:
                self._buffer[key] = {
                    "utterance": utterance,
                    "updated": datetime.now(),
                }

    async def flush_stale(self) -> None:
        """バックグラウンドタスクで定期呼び出し。タイムアウトした断片を強制確定。"""
        now = datetime.now()
        stale_keys = []
        async with self._lock:
            for k, v in self._buffer.items():
                if (now - v["updated"]).total_seconds() > TIMEOUT_SECS:
                    stale_keys.append(k)
            for k in stale_keys:
                entry = self._buffer.pop(k)
                logger.debug("Force-flushing stale utterance: %s", entry["utterance"].text[:50])
                await self._on_complete(entry["utterance"])
