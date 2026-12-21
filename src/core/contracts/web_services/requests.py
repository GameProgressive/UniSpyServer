from .base import RequestBase


class SubmissionRequest(RequestBase):
    new_session_id: str = ""
    new_connection_id: str = ""
    game_id: int | None = None
    adapter_fields: dict[str, str] | None = None
    authoritative: bool | None = None
