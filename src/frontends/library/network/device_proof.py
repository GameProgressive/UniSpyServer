"""Online-only device signer. The private key never crosses the launcher pipe."""

import base64
import hashlib
import os
import time
from pathlib import Path
from uuid import uuid4

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    PublicFormat,
    PrivateFormat,
    NoEncryption,
)


def encode(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def load_device_key(directory: Path):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / "device.ed25519"
    if not path.exists():
        key = Ed25519PrivateKey.generate()
        temp = directory / str(uuid4())
        with os.fdopen(
            os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb"
        ) as stream:
            stream.write(
                key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
            )
        try:
            os.link(temp, path)
        except FileExistsError:
            pass
        finally:
            temp.unlink()
    if path.is_symlink() or (os.name == "posix" and path.stat().st_mode & 0o077):
        raise PermissionError("Insecure device key permissions")
    return Ed25519PrivateKey.from_private_bytes(path.read_bytes())


def sign(key, url, *, token=None, nonce=None, method="POST", **fields):
    public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    jwk = dict(kty="OKP", crv="Ed25519", x=encode(public))
    if token:
        fields["ath"] = encode(hashlib.sha256(token.encode("ascii")).digest())
    if nonce:
        fields["nonce"] = nonce
    return jwt.encode(
        dict(
            fields,
            iat=int(time.time()),
            jti=str(uuid4()),
            htm=method,
            htu=url.split("?", 1)[0],
        ),
        key,
        algorithm="EdDSA",
        headers={"typ": "dpop+jwt", "jwk": jwk},
    )


if __name__ == "__main__":
    # Print only the public key thumbprint for out-of-band operator approval.
    import json

    device = load_device_key(Path.home() / ".unispy" / "service")
    public = device.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    jwk = dict(kty="OKP", crv="Ed25519", x=encode(public))
    print(
        encode(
            hashlib.sha256(
                json.dumps(jwk, sort_keys=True, separators=(",", ":")).encode()
            ).digest()
        )
    )
