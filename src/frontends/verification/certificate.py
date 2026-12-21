import hashlib
import hmac
import struct
import time
from pathlib import Path
from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from struct import pack


def signed_data(certificate: dict[str, str]) -> bytes:
    fields = {key.lower(): value for key, value in certificate.items()}
    numbers = (
        "length",
        "version",
        "partnercode",
        "namespaceid",
        "userid",
        "profileid",
        "expiretime",
    )
    return (
        pack("<7I", *(int(fields[key]) for key in numbers))
        + fields["profilenick"].encode("ascii")
        + fields["uniquenick"].encode("ascii")
        + fields.get("cdkeyhash", "").encode("ascii")
        + bytes.fromhex(fields["peerkeymodulus"])
        + bytes.fromhex(fields["peerkeyexponent"]).lstrip(b"\0")
        + bytes.fromhex(fields["serverdata"])
    )


def _public_key(runtime_options: dict[str, str]) -> rsa.RSAPublicKey:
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
    certificate: dict[str, str], proof: str, runtime_options: dict[str, str]
) -> tuple[int, int] | None:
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
        _public_key(runtime_options).verify(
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
    return profile, user


def authenticate(values: dict) -> None:
    from core.settings import runtime_options

    fields = values.pop("certificate", None)
    proof = values.pop("proof", None)
    values["certificate_present"] = fields is not None or proof is not None
    values["identity"] = None
    if isinstance(fields, dict) and isinstance(proof, str):
        fields = {k: v or "" for k, v in fields.items() if not k.startswith("@")}
        if all(isinstance(v, str) for v in fields.values()):
            values["identity"] = verify(
                {k: v.strip() for k, v in fields.items()},
                proof.strip(),
                runtime_options,
            )
