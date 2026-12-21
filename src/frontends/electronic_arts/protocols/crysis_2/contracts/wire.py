from urllib.parse import parse_qsl

from core.contracts.gateway import Response
from core.contracts.web_command import WebCommand

from .crysis import render

UPLOAD_PATHS = {
    "/mycrysislite_dev/telemetry/filestore.php",
    "/~cryuser/telemetry/filestore.php",
    "/~steven/telemetry/filestore.php",
}


def exchange(name, request, call):
    if request.path in UPLOAD_PATHS:
        if request.method != "POST":
            return Response(status=405)
    elif request.path.startswith("/webdata/pc/"):
        if request.method not in ("GET", "HEAD"):
            return Response(status=405)
    else:
        return Response(status=404)
    data = WebCommand()
    try:
        data.pairs = parse_qsl(
            request.query, keep_blank_values=True, errors="strict", max_num_fields=64
        )
    except ValueError:
        data.pairs = None
    return render(call(request.model_copy(update={"query": ""}), data))
