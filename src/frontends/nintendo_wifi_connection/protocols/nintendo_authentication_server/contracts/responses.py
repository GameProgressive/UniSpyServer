from core.contracts.nintendo_wifi_connection.http import Response

from ..abstractions.contracts import ResponseBase
from . import results


class NASResponse(ResponseBase):
    _result: results.NASResult

    def __init__(self, result: results.NASResult) -> None:
        assert isinstance(result, results.NASResult)
        super().__init__(result)

    def build(self) -> None:
        from datetime import UTC, datetime

        from frontends.nintendo_wifi_connection.library.form import encode_dwc_form

        r = self._result
        if r.outcome == "health":
            self.sending_buffer = Response(
                body=b"ok",
                headers={
                    "content-type": "text/html; charset=utf-8",
                    "x-organization": "Nintendo",
                    "server": "BigIP",
                    "node": r.node,
                },
            )
            return
        if r.outcome:
            if r.outcome == "login":
                fields = dict(
                    retry="0", returncd="001", locator="gamespy.com", token=r.token
                )
            elif r.outcome == "created":
                fields = dict(retry="0", returncd="002", userid=str(r.user_id))
            elif r.outcome == "locate":
                fields = dict(
                    retry="0", returncd="007", statusdata="Y", svchost=r.host or "n/a"
                )
                fields["servicetoken" if r.service_token else "token"] = r.token
            elif r.outcome == "filter":
                flags = {
                    "prwords" + region: "".join("1" if flag else "0" for flag in values)
                    for region, values in r.matches.items()
                }
                fields = dict(
                    prwords="".join(
                        "1" if "1" in row else "0"
                        for row in zip(*flags.values(), strict=True)
                    ),
                    returncd="000",
                    **flags,
                )
            else:
                fields = dict(
                    retry="1",
                    returncd="3915",
                    locator="gamespy.com",
                    reason="Invalid NAS action."
                    if r.outcome == "unsupported"
                    else r.reason,
                )
            fields["datetime"] = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
            r.headers = {"content-type": "text/plain; charset=utf-8", "node": r.node}
            r.body = encode_dwc_form(fields)
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
