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


def statistics_query(game: str, page: str, pid: str = ""):
    pages = {
        "playerratings.asp": "ratings",
        "playertimes.asp": "times",
        "ratings.txt": "skaters",
        "hs_at.txt": "score",
        "bc_at.txt": "combo",
        "hs_mo.txt": "recent_score",
        "bc_mo.txt": "recent_combo",
    }
    category = int(page[4]) if page.startswith("top_") else 0
    profile = int(pid) if re.fullmatch("[0-9]{1,10}", pid) else 0
    return {
        "game": game,
        "page": pages.get(page, "best"),
        "category": category,
        "pid": profile if profile < 2**31 else 0,
    }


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
                handler.conn,
                statistics_query(game, match[3].lower(), pid),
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
    content = render_page(result.json()).encode()
    handler.send_response(200)
    handler.send_header("Content-Type", "text/plain; charset=utf-8")
    handler.send_header("Content-Length", str(len(content)))
    handler.end_headers()
    if handler.command != "HEAD":
        handler.conn._client.log_network_sending(content)
        handler.wfile.write(content)
    return True


def render_page(page):
    import re
    from datetime import date, timedelta

    def lines(rows):
        return "".join(
            f"{score}:{rating}:{nick}\n"
            for score, rating, nick in rows
            if nick and not re.search(r"[\x00-\x1f\x7f]", nick)
        )

    if "values" in page:
        return "".join(f"{n}\n" for n in page["values"])
    if "best" in page:
        return str(page["best"])
    if "scores" in page:
        return lines(page["scores"])
    out = []
    if page["since"] is not None:
        start = date(1970, 1, 1) + timedelta(days=page["since"])
        out.append(f"{start.month}/{start.day}/{start.year}\n")
    from ..contracts.match import LEVELS

    for level, rows in page["levels"]:
        crc = LEVELS[page["package"]][level - 1]
        out.append(f"Level:{crc}\n" + lines(rows))
    return "".join(out)
