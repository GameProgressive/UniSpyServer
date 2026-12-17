"""Gateway for BrigadesService.svc and its optional internal match feed."""

import hmac
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session

import core.contracts.gamespy.brigades_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.gamespy.certificate import verify
from backends.protocols.gamespy.web_services.data import profile_for
from core.contracts.gamespy.brigades_results import BrigadesResult
from core.contracts.gateway import Request
from core.settings import runtime_options

from . import data as storage
from . import soap
from .data import Store
from .requests import BrigadesRequest
from .responses import BrigadesResponse

Identifier = Annotated[int, Field(ge=0, le=0xFFFFFFFF)]
Label = Annotated[
    str, Field(max_length=128, pattern=r"^[^\x00-\x08\x0b\x0c\x0e-\x1f]*$")
]


class Match(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    brigade_id: Identifier
    match_id: Identifier
    instigating_profile_id: Identifier
    target_profile_id: Identifier | None = None
    access_level: int = Field(ge=1, le=31)
    action: Label
    notes: str = Field(max_length=2048, pattern=r"^[^\x00-\x08\x0b\x0c\x0e-\x1f]*$")
    source_profile_nickname: Label | None = None
    target_profile_nickname: Label | None = None


def _match(db: Session, request: Request, authorization: str) -> BrigadesResult:
    token = runtime_options.get("UNISPY_BRIGADES_INTERNAL_TOKEN")
    if not token:
        return BrigadesResult(status=404)
    if request.method != "POST":
        return BrigadesResult(status=405)
    if not hmac.compare_digest(authorization.encode(), f"Bearer {token}".encode()):
        return BrigadesResult(status=401)
    try:
        entry = Match.model_validate_json(request.body)
    except ValidationError:
        return BrigadesResult(status=400)
    if not entry.action or not entry.match_id:
        return BrigadesResult(status=400)
    game = storage.select_brigades_groups(db, {"bid": entry.brigade_id})
    if game is None:
        return BrigadesResult(status=404)
    store = Store(db, game, entry.instigating_profile_id)
    store.bid = entry.brigade_id
    store.record(
        entry.action,
        entry.target_profile_id or 0,
        notes=entry.notes,
        access=entry.access_level,
        match=entry.match_id,
        actor_name=entry.source_profile_nickname or "",
        target_name=entry.target_profile_nickname or "",
    )
    return BrigadesResult(status=204)


def _authenticate(
    db: Session, command: fnt.BrigadesCommand, game: int, token: str
) -> int | None:
    if command.certificate is None and command.proof is None:
        return profile_for(db, game, token) if token else None
    if not command.certificate or not command.proof:
        return None
    actor = verify(db, command.certificate, command.proof.strip(), game)
    if token and actor != profile_for(db, game, token):
        return None
    return actor


class BrigadesHandler(HandlerBase[BrigadesRequest]):
    _request: BrigadesRequest
    _result: BrigadesResult
    response: BrigadesResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request.data)

    def _process(self, db: Session, request: fnt.BrigadesRequest) -> BrigadesResult:
        headers = {k.lower(): v for k, v in request.headers.items()}
        if len(headers) != len(request.headers):
            return BrigadesResult(status=400)
        if request.path == "/internal/brigades/matches":
            return _match(db, request, headers.get("authorization", ""))
        if request.path != "/BrigadesService.svc":
            return BrigadesResult(status=404)
        if request.method == "GET":
            return BrigadesResult(
                headers={"Content-Type": "text/plain; charset=utf-8"},
                body=b"GameSpy Brigades endpoint",
            )
        if request.method != "POST":
            return BrigadesResult(status=405)
        try:
            action = soap.parse(request, headers.get("soapaction", ""))
        except ValueError:
            return BrigadesResult(status=400, body=b"Malformed SOAP body or action")
        try:
            node = request.command.fields.model_dump(by_alias=True, exclude_none=True)
            game = request.command.game_id
            if request.command.malformed or game is None or game >= 2**31:
                raise ValueError
            actor = _authenticate(
                db, request.command, game, headers.get("sessiontoken", "")
            )
            if actor is None:
                return soap.response(action, status=3, message="Invalid certificate")
            if action == "BrigadeLogoUpdate":
                if (
                    request.command.fields.file_id is None
                    or request.command.fields.brigade_id is None
                ):
                    raise ValueError
                Store(db, game, actor).group(request.command.fields.brigade_id)
                return soap.response(
                    action, status=1, message="Logo updates are not supported"
                )
            with db.begin_nested():
                rows = Store(db, game, actor).execute(action, node)
            return soap.response(action, rows)
        except soap.Rejected as err:
            return soap.response(action, code=err.code, message=str(err))
        except ValueError:
            return soap.response(action, status=1, message="Malformed request")
