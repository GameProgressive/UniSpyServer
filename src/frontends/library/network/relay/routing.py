"""Deliver traffic only between live, ready relay endpoints."""


def forward(source, target, kind, payload):
    if not source.ready or not target or not target.ready or not target.peer:
        return
    target.last = source.last
    target.peer.send(kind, target.role, payload)
