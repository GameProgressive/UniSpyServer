"""Legacy Statsmaster pages share the WebServices HTTP listener."""

import re
from urllib.parse import parse_qs, urlsplit

from core.configs import CONFIG
from frontends.gamespy.library.exceptions.general import UniSpyException
from frontends.gamespy.library.network.backend_client import backend
from frontends.gamespy.library.network.http_handler import HttpHandler
from frontends.library.network.envelope import client_body

_PAGE = re.compile(
    r"/(?:games/([a-z0-9_-]{1,64})/web|([a-z0-9_-]{1,64}))/"
    r"(playertimes\.asp|playerratings\.asp|top_[123]\.txt|(?:hs|bc)_(?:mo|at)\.txt|ratings\.txt)",
    re.I,
)


def serve_statistics(handler: HttpHandler) -> bool:
    url = urlsplit(handler.path)
    match = _PAGE.fullmatch(url.path)
    if not match:
        return False
    if handler.command not in ("GET", "HEAD", "POST"):
        handler.send_error(405)
        return True
    game = (match[1] or match[2]).lower()
    try:
        query = url.query
        if (
            handler.command == "POST"
            and handler.headers.get("Content-Length", "0") != "0"
        ):
            if (
                handler.headers.get_content_type()
                != "application/x-www-form-urlencoded"
            ):
                handler.send_error(415)
                return True
            body = handler.read_body(65536)
            handler.conn._client.log_network_receving(body)
            query += "&" + body.decode("ascii")
        pid = parse_qs(query, max_num_fields=64).get("pid", [""])[0]
        result = backend.post(
            f"{CONFIG.frontend.backend.http_url}/GameSpy/GameStatus/StatisticsHandler",
            json=client_body(
                handler.conn, {"game": game, "page": match[3].lower(), "pid": pid}
            ),
        )
    except (OverflowError, ValueError):
        handler.send_error(400)
        return True
    except UniSpyException:
        handler.send_error(503)
        return True
    if result.status_code != 200:
        handler.send_error(404 if result.status_code == 404 else 503)
        return True
    handler.send_response(200)
    handler.send_header("Content-Type", "text/plain; charset=utf-8")
    handler.send_header("Content-Length", str(len(result.content)))
    handler.end_headers()
    if handler.command != "HEAD":
        handler.conn._client.log_network_sending(result.content)
        handler.wfile.write(result.content)
    return True
