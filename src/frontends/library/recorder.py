"""Bounded, opt-in diagnostics. Never serialize arbitrary values or exception text."""

import json
import logging
import os
import threading
from contextvars import ContextVar
from datetime import UTC, datetime
from functools import wraps
from pathlib import Path
from time import perf_counter
from traceback import walk_tb
from typing import TYPE_CHECKING
from uuid import uuid4

from pydantic import BaseModel

from core.contracts.http_data import HttpData

if TYPE_CHECKING:
    from core.configs import RecorderConfig

_GP = {"PresenceConnectionManager", "PresenceSearchPlayer"}
_KEYS = frozenset(
    b"login lc challenge response proof pass password passenc authtoken partnerid "
    b"uniquenick nick user userid profileid sesskey lt id namespaceid email "
    b"error err fatal errmsg cur check ka status bm msg final logout newuser "
    b"newprofile getprofile quiet gamename sdkrevision port productid".split()
)
_NUMBERS = {b"err", b"cur", b"lc", b"id"}
_SAFE = (
    "status",
    "error_code",
    "response_code",
    "version",
    "port",
    "namespace_id",
    "game_id",
)
_current: ContextVar[dict | None] = ContextVar("protocol_trace", default=None)


def _wire(value, gp):
    if isinstance(value, HttpData):
        return {"body_bytes": len(value.body.encode()), "format": "http"}
    if not isinstance(value, bytes):
        return {"format": "opaque"}
    result: dict[str, object] = {"bytes": len(value)}
    if gp and value.startswith(b"\\"):
        # Only known field names and small numeric diagnostics survive. Never
        # treat an arbitrary binary blob or a free-text value as a log string.
        parts = value[:4096].split(b"\\", 128)
        fields = []
        for key, item in zip(parts[1::2], parts[2::2]):
            name = key.decode("ascii") if key in _KEYS else "?"
            safe = key in _NUMBERS and item.isdigit() and len(item) <= 9
            fields.append([name, int(item) if safe else ("***" if item else "")])
        result.update(fields=fields, final=value.endswith(b"\\final\\"))
    return result


def _shape(value):
    shape: dict[str, object]
    if isinstance(value, BaseModel):
        data = {k: getattr(value, k, None) for k in type(value).model_fields}
        shape = {
            "model": type(value).__name__,
            "fields": [k for k, v in data.items() if v is not None][:64],
        }
    elif isinstance(value, dict):
        data = value
        shape = {"field_count": len(value)}
        for name in ("data", "result", "exception_data"):
            nested = data.get(name)
            if isinstance(nested, dict):
                shape[name] = {"field_count": len(nested), **_numbers(nested)}
    else:
        return {"format": "opaque"}
    return {**shape, **_numbers(data)}


def _numbers(data):
    return {
        k: data[k]
        for k in _SAFE
        if type(data.get(k)) is int and 0 <= data[k] <= 2147483647
    }


class ProtocolRecorder:
    def __init__(self):
        self.config: RecorderConfig | None = None
        self.lock = threading.Lock()
        self.warned = False

    def configure(self, config: "RecorderConfig"):
        self.config = config if config.enabled else None

    def _warn(self):
        if not self.warned:
            self.warned = True
            logging.getLogger(__name__).warning(
                "Protocol trace unavailable. Check recorder settings and storage."
            )

    def capture(self, stage):
        """Open one trace per frame. Nested dispatch and send share its ID."""

        def decorate(func):
            @wraps(func)
            def wrapped(client, *args, **kwargs):
                config = self.config
                if config is None:
                    return func(client, *args, **kwargs)
                server = getattr(client, "server_config", None)
                name = getattr(server, "server_name", None)
                if (
                    server is None
                    or not isinstance(name, str)
                    or (config.services and name not in config.services)
                ):
                    return func(client, *args, **kwargs)
                parent = _current.get()
                trace: dict | None = None
                token = None
                if parent is None or parent.get("client") is not client:
                    if not getattr(client, "_trace_connection_id", None):
                        client._trace_connection_id = uuid4().hex
                    trace = {
                        "client": client,
                        "start": perf_counter(),
                        "events": [],
                        "service": name,
                        "protocol": server.protocol,
                        "connection_id": client._trace_connection_id,
                        "request_id": uuid4().hex,
                        "time": datetime.now(UTC).isoformat(),
                    }
                    token = _current.set(trace)
                try:
                    if stage == "send":
                        self.event(
                            "response",
                            model=type(
                                args[0] if args else kwargs.get("response")
                            ).__name__,
                        )
                    else:
                        self.event(
                            ("ciphertext" if stage == "received" else "encrypted")
                            if stage in ("received", "write")
                            and client.crypto is not None
                            else stage,
                            wire=args[0] if args else kwargs.get("buffer"),
                        )
                    return func(client, *args, **kwargs)
                except Exception as exc:
                    self.error(exc)
                    raise
                finally:
                    if token is not None and trace is not None:
                        _current.reset(token)
                        try:
                            started = trace.pop("start")
                            trace.pop("client")
                            trace["elapsed_ms"] = round(
                                (perf_counter() - started) * 1000, 3
                            )
                            self._write(trace, config)
                        except Exception:  # noqa: BLE001 - tracing must never interrupt a game
                            self._warn()

            return wrapped

        return decorate

    def event(self, stage, *, wire=None, payload=None, **metadata):
        trace = _current.get()
        if trace is None or "start" not in trace:
            return
        if len(trace["events"]) >= 64:
            trace["truncated"] = True
            return
        try:
            row = {
                "stage": stage,
                "ms": round((perf_counter() - trace["start"]) * 1000, 3),
                **metadata,
            }
            if wire is not None:
                row.update(
                    _wire(
                        wire,
                        trace["service"] in _GP
                        and stage not in ("encrypted", "ciphertext"),
                    )
                )
            if payload is not None:
                row["payload"] = _shape(payload)
            trace["events"].append(row)
        except Exception:  # noqa: BLE001 - tracing must never interrupt a game
            self._warn()

    def error(self, exc):
        trace = _current.get()
        if trace is None or "start" not in trace or "error" in trace:
            return
        trace["error"] = type(exc).__name__
        stack = []
        for frame, line in walk_tb(exc.__traceback__):
            stack.append(
                f"{Path(frame.f_code.co_filename).name}:{line}:{frame.f_code.co_name}"
            )
            if len(stack) >= 12:
                break
        self.event("exception", stack=stack)

    def _write(self, trace, config):
        data = (json.dumps(trace, separators=(",", ":")) + "\n").encode()
        if len(data) > config.max_bytes:
            trace["truncated"] = True
            while trace["events"] and len(data) > config.max_bytes:
                trace["events"].pop()
                data = (json.dumps(trace, separators=(",", ":")) + "\n").encode()
        with self.lock:
            directory = Path(config.directory).expanduser()
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            path = directory / f"protocol-{os.getpid()}.jsonl"
            if path.exists() and path.stat().st_size + len(data) > config.max_bytes:
                for index in range(config.backups, 0, -1):
                    old = path if index == 1 else Path(f"{path}.{index - 1}")
                    if old.exists():
                        old.replace(f"{path}.{index}")
            flags = (
                os.O_APPEND
                | os.O_WRONLY
                | os.O_CREAT
                | getattr(os, "O_NOFOLLOW", 0)
                | getattr(os, "O_BINARY", 0)
            )
            with os.fdopen(os.open(path, flags, 0o600), "ab") as stream:
                stream.write(data)


recorder = ProtocolRecorder()
