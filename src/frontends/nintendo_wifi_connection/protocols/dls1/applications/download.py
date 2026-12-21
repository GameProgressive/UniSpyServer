import re
from urllib.parse import quote

from core.contracts.nintendo_wifi_connection.http import Request

_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")


def _dls_host(request: Request, url: str) -> str:
    public = url.strip().rstrip("/")
    if public and public.isascii() and not _CONTROL.search(public):
        return public + "/"
    host = request.headers.get("host", "").partition(",")[0].strip()
    if not re.fullmatch(
        r"(?:[\w.-]+|\[[0-9a-fA-F:.]+\])(?::[0-9]{1,5})?", host, re.ASCII
    ):
        host = "127.0.0.1"
    return f"http://{host}/"


def format_download(result, request, fields):
    headers = result.headers
    headers.update(
        {
            "Content-Type": "text/plain; charset=utf-8",
            "X-DLS-Host": _dls_host(request, result.public_url),
        }
    )
    if result.status == 400:
        result.body = b"invalid form body"
    if fields["action"].lower() == "contents" and result.status in (200, 404):
        headers["Content-Type"] = "application/x-dsdl"
        if result.status == 404:
            return
        name = fields.get("contents", "")
        headers["Content-Disposition"] = (
            f'attachment; filename="{name}"'
            if name.isascii() and '"' not in name
            else "attachment; filename*=UTF-8''" + quote(name, safe="")
        )
