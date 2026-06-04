import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from .buffer.fragment import UtteranceBuffer
from .config import settings
from .slack.poster import SlackPoster
from .translation.client import TranslationClient
from .translation.worker import TranslationWorker
from .webhook.router import router

logging.basicConfig(
    level=settings.log_level,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    translation_client = TranslationClient(
        api_key=settings.anthropic_api_key,
        model=settings.anthropic_model,
    )
    slack_poster = SlackPoster(
        bot_token=settings.slack_bot_token,
        channel_id=settings.slack_channel_id,
    )
    worker = TranslationWorker(
        translation_client=translation_client,
        slack_poster=slack_poster,
        queue_size=settings.translation_queue_size,
    )
    buffer = UtteranceBuffer(on_complete=worker.enqueue)

    app.state.buffer = buffer
    app.state.worker = worker
    app.state.slack_poster = slack_poster

    worker_task = asyncio.create_task(worker.run())
    flush_task = asyncio.create_task(_periodic_flush(buffer))

    logger.info("zoom-interpreter started on port %d", settings.port)
    yield

    logger.info("Shutting down: draining queue (%d items)", worker.queue.qsize())
    worker_task.cancel()
    flush_task.cancel()
    await slack_poster.aclose()
    logger.info("Shutdown complete")


async def _periodic_flush(buffer: UtteranceBuffer) -> None:
    while True:
        await asyncio.sleep(3)
        await buffer.flush_stale()


def create_app() -> FastAPI:
    app = FastAPI(title="zoom-interpreter", lifespan=lifespan)
    app.include_router(router)
    return app


app = create_app()
