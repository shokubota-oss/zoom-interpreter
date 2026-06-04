import asyncio
import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)

MAX_RETRIES = 5
BASE_DELAY = 1.0
MAX_CONCURRENT = 3


@dataclass
class TranslationJob:
    utterance: object  # Utterance型（循環インポート回避）


class TranslationWorker:
    """
    asyncio.Queue ベースの翻訳ワーカー。
    - 429: 指数バックオフ（1→2→4→8→16 秒、最大5回）
    - 並列度: Semaphore(3) で Claude API 同時接続数を制限
    """

    def __init__(self, translation_client, slack_poster, queue_size: int = 200) -> None:
        self.client = translation_client
        self.poster = slack_poster
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=queue_size)
        self._semaphore = asyncio.Semaphore(MAX_CONCURRENT)

    async def enqueue(self, utterance) -> None:
        try:
            self.queue.put_nowait(TranslationJob(utterance))
        except asyncio.QueueFull:
            logger.warning("Translation queue full, dropping: %.50s", utterance.text)

    async def run(self) -> None:
        while True:
            job = await self.queue.get()
            asyncio.create_task(self._process(job))
            self.queue.task_done()

    async def _process(self, job: TranslationJob) -> None:
        async with self._semaphore:
            for attempt in range(MAX_RETRIES):
                try:
                    translated, src_lang = await self.client.translate(
                        job.utterance.text, job.utterance.speaker
                    )
                    await self.poster.post(job.utterance, translated, src_lang)
                    return
                except Exception as e:
                    err = str(e).lower()
                    if "429" in err or "rate_limit" in err or "overloaded" in err:
                        delay = BASE_DELAY * (2**attempt)
                        logger.warning(
                            "Rate limited (attempt %d/%d), retrying in %.1fs: %s",
                            attempt + 1, MAX_RETRIES, delay, e,
                        )
                        await asyncio.sleep(delay)
                    else:
                        logger.error("Translation failed (non-retryable): %s", e)
                        return
            logger.error("Max retries exceeded for: %.50s", job.utterance.text)
