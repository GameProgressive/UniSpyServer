import json

from core.contracts.gateway import Response


def _reply(data, status=200):
    return Response(
        body=json.dumps(data).encode(),
        status=status,
        headers={"Content-Type": "application/json", "Cache-Control": "no-store"},
    )
