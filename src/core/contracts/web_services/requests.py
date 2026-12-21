from uuid import UUID

from pydantic import ConfigDict, Field

from .altas.report import Report
from .base import RequestBase
from .sake.requests import RecordField


class SubmissionRequest(RequestBase):
    model_config = ConfigDict(
        ser_json_bytes="base64",
        val_json_bytes="base64",
        json_encoders={},
        allow_inf_nan=False,
    )
    session_id: UUID | None = None
    connection_id: UUID | None = None
    certificate_present: bool = False
    identity: tuple[int, int] | None = None
    snapshot_digest: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")
    report: Report | None = None
    game_id: int | None = None
    adapter_table: str | None = None
    adapter_action: str | None = None
    adapter_owner_id: int | None = None
    adapter_record_id: int | None = None
    adapter_fields: dict[str, RecordField] | None = None
    authoritative: bool | None = None
