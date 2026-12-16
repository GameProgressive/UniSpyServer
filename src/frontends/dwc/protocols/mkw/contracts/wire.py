from xml.etree import ElementTree as ET

from core.contracts.web_command import WebCommand
from frontends.library.transport.xml import operation


def exchange(name, request, path, post):
    data = WebCommand()
    body = request.body
    try:
        if not request.path.startswith("/internal/"):
            body = b""
            if request.method == "POST":
                data.nodes = operation(request.body, soap=False)
                if data.nodes:
                    import base64

                    from core.contracts.dwc.mii import validate_mii

                    cleaned = []
                    for parent, tag, value in data.nodes:
                        if tag == "playerinfobase64":
                            try:
                                player = base64.b64decode(
                                    (value or "").strip(), validate=True
                                )
                                if len(player) != 80 or player[76] > 3:
                                    raise ValueError
                                validate_mii(player[:76])
                                data.players.append(player)
                            except ValueError:
                                data.players.append(None)
                            value = str(len(data.players) - 1)
                        cleaned.append((parent, tag, value))
                    data.nodes = cleaned

    except (ValueError, ET.ParseError):
        data.pairs = None
    clean = request.model_copy(update={"query": "", "body": body})
    return post(
        path, dict(clean.model_dump(mode="json"), data=data.model_dump(mode="json"))
    )
