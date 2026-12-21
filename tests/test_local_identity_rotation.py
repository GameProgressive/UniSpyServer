"""Exercise device persistence with a fake enrollment endpoint and no platform."""

import json
from types import SimpleNamespace
from uuid import uuid4

from frontends.library.network import local_token


def test_enrollment_rotation(tmp_path, monkeypatch):
    monkeypatch.setattr(local_token.Path, "home", lambda: tmp_path)
    backend, device = str(uuid4()), str(uuid4())
    calls = []

    def post(self, url, json, **kwargs):
        calls.append(json)
        n = len(calls)
        return SimpleNamespace(
            status_code=200,
            json=lambda: dict(
                backend_id=backend,
                frontend_id=device,
                frontend_token=f"access-{n}",
                renewal=f"renew-{n}",
                expires_in=900,
            ),
        )

    monkeypatch.setattr(local_token.requests.Session, "post", post)
    endpoint = SimpleNamespace(http_url="http://localhost:8080")
    first, second = uuid4(), uuid4()
    local_token.renew(endpoint, first, True)
    local_token.renew(endpoint, second, True)
    assert calls[1].pop("request_id")
    assert calls == [
        {"instance_id": str(first)},
        {"instance_id": str(second), "frontend_id": device, "renewal": "renew-1"},
    ]
    saved = next((tmp_path / ".unispy" / "frontends").iterdir())
    assert json.loads(saved.read_text()) == dict(
        backend_id=backend, frontend_id=device, renewal="renew-2"
    )


def test_shared_uses_separate_registration(tmp_path, monkeypatch):
    monkeypatch.setattr(local_token.Path, "home", lambda: tmp_path)
    calls = []

    def post(self, url, json, **kwargs):
        calls.append(json)
        return SimpleNamespace(
            status_code=200,
            json=lambda: dict(
                backend_id=str(uuid4()),
                frontend_id=str(uuid4()),
                renewal="renew",
                frontend_token="opaque",
                expires_in=900,
            ),
        )

    monkeypatch.setattr(local_token.requests.Session, "post", post)
    endpoint = SimpleNamespace(http_url="http://localhost:8080")
    local_token.renew(endpoint, uuid4(), True)
    local_token.renew(endpoint, uuid4(), True, shared=True)
    assert calls[1]["shared"] is True and "renewal" not in calls[1]
    assert len(list((tmp_path / ".unispy" / "frontends").iterdir())) == 2
