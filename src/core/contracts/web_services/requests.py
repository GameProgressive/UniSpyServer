from .base import RequestBase


class SubmissionRequest(RequestBase):
    new_session_id: str = ""
    new_connection_id: str = ""
    game_id: int | None = None
    adapter_table: str | None = None
    adapter_action: str | None = None
    adapter_owner_id: int | None = None
    adapter_record_id: int | None = None
    adapter_fields: dict[str, dict[str, int | float | str]] | None = None
    authoritative: bool | None = None
