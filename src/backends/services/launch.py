"""Admit online launches, with shared replay protection across all nodes."""

from uuid import UUID
from sqlalchemy import text
from sqlalchemy.orm import Session
from backends.library.database.engine import get_engine
from . import deployment, dpop


def platform(path, info):
    provider = deployment.provider
    if not isinstance(provider, deployment.UniSpyNetAuthentication):
        raise ValueError("Online provider required")
    payload = {"frontend_token": info["frontend_token"]}
    if path == "bind":
        payload.update(nonce=info["nonce"], dpop_proof=info["dpop_proof"])
    return provider.post("backends/" + path, payload, provider.refresh())


def status(claims, info):
    # Cached checks are scoped to one signed JWT, never to a caller-provided ID.
    params = dict(token=UUID(claims["jti"]), backend=deployment.provider.id)
    with Session(get_engine()) as db, db.begin():
        origin = db.scalar(
            text("""SELECT public_origin FROM common.launch_checks WHERE
            token_id=:token AND backend_id=:backend AND expires_at>now()"""),
            params,
        )
        if origin:
            return origin
    result = platform("launch-status", info)
    if result["backend_id"] != str(deployment.provider.id):
        raise ValueError("Cluster mismatch")
    with Session(get_engine()) as db, db.begin():
        db.execute(text("DELETE FROM common.launch_checks WHERE expires_at<=now()"))
        db.execute(
            text("""INSERT INTO common.launch_checks VALUES(:token,:backend,:origin,now()+interval '30 seconds')
            ON CONFLICT DO NOTHING"""),
            dict(params, origin=result["public_origin"]),
        )
    return result["public_origin"]


def authorize(claims, info, path, method, nonce=None):
    if path == "/identity/bind" and method == "POST":
        # UniSpyNet atomically validates the original proof and consumes the nonce.
        platform("bind", info)
        return {"bound": True}
    challenge = path == "/identity/challenge" and method == "POST"
    result = platform("launch-challenge", info) if challenge else None
    origin = result["public_origin"] if result else status(claims, info)
    thumbprint, proof_id = dpop.verify(
        info["dpop_proof"],
        origin + path,
        method=method,
        token=info["frontend_token"],
        nonce=nonce,
    )
    if thumbprint != claims["cnf"]["jkt"]:
        raise ValueError("Device mismatch")
    with Session(get_engine()) as db, db.begin():
        db.execute(text("DELETE FROM common.device_proofs WHERE expires_at<=now()"))
        if not db.scalar(
            text("""INSERT INTO common.device_proofs VALUES(:key,:proof,now()+interval '2 minutes')
            ON CONFLICT DO NOTHING RETURNING proof_id"""),
            dict(key=thumbprint, proof=proof_id),
        ):
            raise ValueError("Replay")
    return {"nonce": result["nonce"]} if result else None
