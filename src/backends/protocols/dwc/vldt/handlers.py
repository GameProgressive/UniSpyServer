"""Gen V random matchup and GTS soft validation of encrypted party records."""

from sqlalchemy.orm import Session

from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.dwc.http import Response

from .data import _RECORD_SIZE, _tail, valid_record
from .requests import PokemonValidationRequest
from .responses import PokemonValidationResponse


class PokemonValidationHandler(HandlerBase[PokemonValidationRequest]):
    _request: PokemonValidationRequest
    _result: Response
    response: PokemonValidationResponse

    def _request_check(self) -> None:
        self._error = self._request.check()

    def _data_operate(self) -> None:
        if self._error:
            self._result = Response(status=self._error)
            return
        if self._request.path == "/" and self._request.method in ("GET", "HEAD"):
            self._result = Response(
                body=b"ok", headers={"Content-Type": "text/plain; charset=utf-8"}
            )
            return
        self._result = self._process(self._session, self._request)

    def _process(self, db: Session, request: PokemonValidationRequest) -> Response:
        if request.path != "/pokemon/validate":
            return Response(status=404)
        if request.method != "POST":
            return Response(status=405)
        token, _, payload = request.body.partition(b"\0")
        try:
            token.decode("utf-8")
        except UnicodeDecodeError:
            return Response(status=400)
        if payload[:2] not in (b"\0\0", b"\0\1") or (len(payload) - 2) % _RECORD_SIZE:
            return Response(status=400)
        try:
            tail = _tail()
        except ValueError:
            return Response(status=503)
        results = bytearray([0])
        for pos in range(2, len(payload), _RECORD_SIZE):
            valid = valid_record(payload[pos : pos + _RECORD_SIZE])
            if not valid:
                results[0] = 1
            results.extend(bytes(4) if valid else b"\0\0\0\x3c")
        return Response(
            body=bytes(results) + tail, headers={"Content-Type": "text/plain"}
        )
