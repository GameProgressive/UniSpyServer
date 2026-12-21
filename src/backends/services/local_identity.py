from hashlib import sha256
import secrets
import hmac
from uuid import UUID, uuid4, uuid5
from backends.library.database.common import FrontendInfo
from backends.library.database.identity import Binding
from fastapi import HTTPException
from pydantic import BaseModel, Field
from datetime import UTC, datetime, timedelta
from sqlalchemy.orm import Session
from backends.library.database.identity import Device, Instance
from backends.library.database.engine import get_engine
from . import deployment


class Enrollment(BaseModel):
    shared: bool = Field(default=False, strict=True)
    instance_id: UUID
    frontend_id: UUID | None = None
    request_id: UUID | None = None
    renewal: str | None = Field(default=None, max_length=128, repr=False)


def digest(value):
    return sha256(value.encode()).digest()


def enroll(body: Enrollment):
    if (
        not isinstance(deployment.provider, deployment.LocalAuthentication)
        or not body.instance_id.int
    ):
        raise HTTPException(403, "Local registration unavailable")
    if body.shared:
        from core.configs import CONFIG

        if not CONFIG.backend.authentication.allow_shared_local:
            raise HTTPException(403, "Shared LAN enrollment disabled")
    token, renewal = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    device_id = body.frontend_id or uuid4()
    backend = deployment.provider.id
    with Session(get_engine()) as db, db.begin():
        if body.frontend_id is None and body.renewal is None:
            db.add(
                Device(
                    shared=body.shared,
                    id=device_id,
                    backend_id=backend,
                    renewal_digest=digest(renewal),
                )
            )
            db.flush()
        else:
            device = db.get(Device, device_id, with_for_update=True)
            now = datetime.now(UTC)
            proof = digest(f"{body.renewal}:{body.instance_id}:{body.request_id}")
            retry = bool(
                device
                and body.request_id
                and device.retry_digest
                and device.retry_until
                and device.retry_until > now
                and secrets.compare_digest(device.retry_digest, proof)
            )
            if (
                not device
                or device.shared != body.shared
                or device.disabled
                or device.backend_id != backend
                or not retry
                and not secrets.compare_digest(
                    device.renewal_digest, digest(body.renewal or "")
                )
            ):
                raise HTTPException(403, "Local enrollment revoked or expired")
            previous = db.get(Instance, device_id)
            if previous and previous.instance_id != body.instance_id:
                old_owner = uuid5(
                    previous.instance_id, f"{device_id}:{backend}:{device_id}"
                )
                db.query(FrontendInfo).where(
                    FrontendInfo.instance_id == old_owner
                ).update({"instance_id": UUID(int=0)})
                db.query(Binding).where(
                    Binding.frontend_id == device_id,
                    Binding.instance_id == previous.instance_id,
                ).delete()
            if body.request_id and body.renewal:
                # Exactly the same authenticated renewal can recover a lost reply on any node.
                renewal = hmac.digest(
                    body.renewal.encode(), b"renew:" + proof, "sha256"
                ).hex()
                token = hmac.digest(
                    body.renewal.encode(), b"access:" + proof, "sha256"
                ).hex()
                if retry:
                    if previous is None:
                        raise HTTPException(403, "Enrollment unavailable")
                    return dict(
                        backend_id=backend,
                        frontend_id=device_id,
                        renewal=renewal,
                        frontend_token=token,
                        expires_in=max(
                            1, int((previous.expires_at - now).total_seconds())
                        ),
                    )
                device.retry_digest = proof
                device.retry_until = now + timedelta(seconds=90)
            else:
                device.retry_digest = None
                device.retry_until = None
            device.renewal_digest = digest(renewal)
        db.merge(
            Instance(
                frontend_id=device_id,
                instance_id=body.instance_id,
                access_digest=digest(token),
                expires_at=datetime.now(UTC) + timedelta(seconds=900),
            )
        )
    return dict(
        backend_id=backend,
        frontend_id=device_id,
        renewal=renewal,
        frontend_token=token,
        expires_in=900,
    )


def validate(info):
    with Session(get_engine()) as db:
        result = (
            db.query(Instance.expires_at, Device.shared)
            .join(Device, Device.id == Instance.frontend_id)
            .where(
                Device.disabled.is_(False),
                Device.backend_id == deployment.provider.id,
                Device.id == UUID(info["frontend_id"]),
                Instance.instance_id == UUID(info["instance_id"]),
                Instance.access_digest == digest(info["frontend_token"]),
                Instance.expires_at > datetime.now(UTC),
            )
            .one_or_none()
        )
    if not result:
        raise ValueError("Invalid local credential")
    return dict(
        sub=info["frontend_id"],
        sid=str(deployment.provider.id),
        frontend_id=info["frontend_id"],
        instance_id=info["instance_id"],
        exp=int(result[0].timestamp()),
        deployment="shared" if result[1] else "personal",
    )
