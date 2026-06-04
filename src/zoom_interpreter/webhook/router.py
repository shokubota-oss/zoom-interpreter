import hashlib
import json
import logging

from fastapi import APIRouter, Header, HTTPException, Request, status

from ..buffer.fragment import Utterance
from ..config import settings
from .verifier import verify_zoom_webhook

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/health")
async def health():
    return {"status": "ok"}


@router.post("/webhook")
async def zoom_webhook(request: Request):
    body_bytes = await verify_zoom_webhook(request, settings.zoom_webhook_secret_token)
    data = json.loads(body_bytes)
    event = data.get("event", "")

    # URL Validation チャレンジ（Zoom Marketplace App 登録時）
    if event == "endpoint.url_validation":
        plain_token = data.get("payload", {}).get("plainToken", "")
        encrypted = hashlib.sha256(
            (settings.zoom_webhook_secret_token + plain_token).encode()
        ).hexdigest()
        return {"plainToken": plain_token, "encryptedToken": encrypted}

    if event == "meeting.transcription_message":
        payload = data.get("payload", {})
        obj = payload.get("object", {})
        transcription = obj.get("transcription", {})

        text = transcription.get("text", "").strip()
        if not text:
            return {"status": "ignored"}

        utterance = Utterance(
            meeting_id=str(obj.get("id", "")),
            speaker=obj.get("participant", {}).get("user_name", "Unknown"),
            text=text,
            is_final=transcription.get("done", False),
        )

        buffer = request.app.state.buffer
        await buffer.feed(utterance)
        return {"status": "ok"}

    logger.debug("Unhandled event: %s", event)
    return {"status": "ignored"}


@router.post("/admin/stop", status_code=status.HTTP_202_ACCEPTED)
async def stop_service(request: Request, x_admin_key: str = Header(...)):
    if x_admin_key != settings.admin_key:
        raise HTTPException(status_code=403, detail="Forbidden")
    import asyncio

    async def _shutdown():
        await asyncio.sleep(0.1)
        import os, signal
        os.kill(os.getpid(), signal.SIGTERM)

    asyncio.create_task(_shutdown())
    return {"status": "shutting_down"}
