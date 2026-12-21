import hashlib
import secrets
import string
from core.settings import runtime_options

from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class WiiConnect24Handler(CmdHandlerBase):
    _request: requests.WiiConnect24Request
    _response: responses.WiiConnect24Response
    _result: results.WiiConnect24Result

    def _data_operate(self):
        fields = self.fields.get("fields")
        if not self._request.path.startswith("/cgi-bin/") or fields is None:
            return super()._data_operate()
        key = runtime_options.get("UNISPY_WIICONNECT24_HASH_KEY", "").strip()
        if not key:
            self._result = results.WiiConnect24Result(status=503)
            return
        challenge = fields.pop("chlng", "")
        if self._request.path == "/cgi-bin/check.cgi" and not challenge:
            self._result = results.WiiConnect24Result(
                body=b"cd=320\nmsg=Unable to parse parameters.\n",
                headers={
                    "content-type": "text/plain;charset=utf-8",
                    "server": "WiiConnect24",
                },
            )
            return
        account = self._request.path == "/cgi-bin/account.cgi"
        credentials = b""
        if account:
            for field, length in (("passwd", 16), ("mlchkid", 32)):
                fields[field] = "".join(
                    secrets.choice(string.ascii_letters + string.digits)
                    for _ in range(length)
                )
            credentials = (
                f"passwd={fields['passwd']}\nmlchkid={fields['mlchkid']}\n".encode()
            )
        from frontends.library.passwords import enroll, lookup, unlock

        if raw := fields.pop("passwd", ""):
            secret = f"{key}\n{raw}".encode()
            if account:
                fields["passwd"], self.fields["grant_envelope"] = enroll("wc24", secret)
            else:
                fields["passwd"] = unlock("wc24", secret, lookup(self))
        if fields.get("mlchkid"):
            fields["mlchkid"] = hashlib.sha256(
                f"{key}\n{fields['mlchkid']}".encode()
            ).hexdigest()
        super()._data_operate()
        if self._result.mail_fields is not None:
            self._result.body = "".join(
                f"{k}={v}\n" for k, v in self._result.mail_fields.items()
            ).encode()
        if account and self._result.body.startswith(b"cd=100\n"):
            self._result.body += credentials

    def _response_construct(self):
        from ..contracts.mail import check_reply, delivery

        if self._result.delivery is not None:
            self._result.body, self._result.headers = delivery(*self._result.delivery)

        if self._result.mail_check is not None:
            self._result.body = check_reply(
                self._result.mail_check, (self._request.fields or {})["chlng"]
            )
        super()._response_construct()
