from urllib.parse import parse_qsl

from core.contracts.web_command import WebCommand

from .crysis import render


def exchange(name, request, call):
    data = WebCommand()
    try:
        data.pairs = parse_qsl(
            request.query, keep_blank_values=True, errors="strict", max_num_fields=64
        )
    except ValueError:
        data.pairs = None
    return render(call(request.model_copy(update={"query": ""}), data))
