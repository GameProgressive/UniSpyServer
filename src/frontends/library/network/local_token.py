"""Device-owned renewal state. Access credentials never go to disk."""

import hashlib
import json
import os
import time
from pathlib import Path
from uuid import UUID, uuid4

import requests


def renew(endpoint, instance, verify, *, shared=False):
    origin = endpoint.http_url
    directory = Path.home() / ".unispy" / "frontends"
    directory.mkdir(mode=0o700, exist_ok=True, parents=True)
    path = (
        directory
        / hashlib.sha256((("shared:" if shared else "") + origin).encode()).hexdigest()
    )
    state = json.loads(path.read_text()) if path.exists() else {}
    request: dict[str, str | bool] = {"instance_id": str(instance)}
    if shared:
        request["shared"] = True
    if state:
        request.update(
            frontend_id=state["frontend_id"],
            renewal=state["renewal"],
            request_id=str(uuid4()),
        )
    with requests.Session() as session:
        session.trust_env = False
        response = None
        for attempt in range(4):
            try:
                response = session.post(
                    origin + "/identity/local",
                    json=request,
                    verify=verify,
                    timeout=(3, 10),
                    allow_redirects=False,
                )
                if response.status_code < 500 or attempt == 3:
                    break
            except (requests.Timeout, requests.ConnectionError):
                if attempt == 3:
                    raise
            time.sleep(2**attempt)
        if response is None or response.status_code != 200:
            raise RuntimeError(
                "Local enrollment failed. Check mode and device registration."
            )
        issued = response.json()
    for name in ("frontend_id", "backend_id"):
        UUID(issued[name])
        if state and issued[name] != state[name]:
            raise RuntimeError("Local deployment or device changed")
    temp = path.with_suffix("." + str(uuid4()))
    with os.fdopen(
        os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w"
    ) as out:
        json.dump({k: issued[k] for k in ("backend_id", "frontend_id", "renewal")}, out)
    os.replace(temp, path)
    return issued
