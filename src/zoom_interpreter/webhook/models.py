from pydantic import BaseModel


class ZoomParticipant(BaseModel):
    user_name: str = "Unknown"
    user_id: str = ""


class ZoomTranscription(BaseModel):
    text: str
    user_id: str = ""
    done: bool = False


class ZoomMeetingObject(BaseModel):
    uuid: str = ""
    id: str = ""
    host_id: str = ""
    participant: ZoomParticipant = ZoomParticipant()
    transcription: ZoomTranscription


class ZoomWebhookPayload(BaseModel):
    account_id: str = ""
    object: ZoomMeetingObject


class ZoomWebhookEvent(BaseModel):
    event: str
    payload: ZoomWebhookPayload | None = None
    event_ts: int = 0
    # URL validation チャレンジ用
    payload_plain_token: str | None = None
