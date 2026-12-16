"""Verify an SDK login certificate and its private-key proof."""

from core.settings import runtime_options
import hashlib
import hmac
import struct
import time
from pathlib import Path

from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from sqlalchemy import select
from sqlalchemy.orm import Session

from backends.library.database.gamespy import Games, Profiles, Users
from core.contracts.web_services.auth.certificate import signed_data

from .partner import allows_title


def _public_key() -> rsa.RSAPublicKey:
    path = runtime_options.get("UNISPY_AUTH_PUBLIC_KEY")
    if path:
        key = serialization.load_pem_public_key(Path(path).read_bytes())
        if isinstance(key, rsa.RSAPublicKey):
            return key
    else:
        private = serialization.load_pem_private_key(
            Path(runtime_options["UNISPY_AUTH_KEY"]).read_bytes(), password=None
        )
        if isinstance(private, rsa.RSAPrivateKey):
            return private.public_key()
    raise ValueError("GameSpy login key must use RSA")


def verify(
    db: Session, certificate: dict[str, str], proof: str, game_id: int | None = None
) -> int | None:
    """Return the authenticated, enabled profile. XML field names ignore case."""
    fields = {key.lower(): value for key, value in certificate.items()}
    if len(fields) != len(certificate):
        return None
    try:
        if int(fields["version"]) != 1 or int(fields["expiretime"]) <= time.time():
            return None
        profile = int(fields["profileid"])
        user = int(fields["userid"])
        if not 0 < profile < 2**31 or not 0 < user < 2**31:
            return None
        data = bytes.fromhex(fields["serverdata"])
        challenge = bytes.fromhex(proof)
        if (
            len(data) != 128
            or len(challenge) != 16
            or not hmac.compare_digest(
                data[96:], hashlib.sha256(data[:96] + challenge).digest()
            )
        ):
            return None
        if (
            len(bytes.fromhex(fields["peerkeymodulus"])) != 128
            or int(fields["peerkeyexponent"], 16) != 65537
        ):
            return None
        _public_key().verify(
            bytes.fromhex(fields["signature"]),
            signed_data(fields),
            padding.PKCS1v15(),
            hashes.MD5(),
        )
    except (
        KeyError,
        OSError,
        TypeError,
        ValueError,
        struct.error,
        InvalidSignature,
        UnsupportedAlgorithm,
    ):
        return None
    if (
        db.scalar(
            select(Profiles.id)
            .join(Users, Users.id == Profiles.user_id)
            .where(
                Profiles.id == profile,
                Users.id == user,
                Users.banned.is_(False),
                Users.deleted.is_(False),
            )
        )
        is None
    ):
        return None
    if game_id is not None:
        game = db.get(Games, game_id)
        if (
            game is None
            or game.disabled
            or not allows_title(db, profile, game.game_name)
        ):
            return None
    return profile
