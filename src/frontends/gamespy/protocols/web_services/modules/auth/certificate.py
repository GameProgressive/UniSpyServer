import hashlib
import secrets


def server_data(peer_private: bytes) -> str:
    """The SDK hashes the minimal big-endian private exponent with MD5.

    Bind a verifier for that proof to the signed opaque field. No private peer
    key or plaintext proof has to be persisted in the frontend or backend.
    """
    nonce = secrets.token_bytes(96)
    proof = hashlib.md5(peer_private.lstrip(b"\x00")).digest()
    return (nonce + hashlib.sha256(nonce + proof).digest()).hex()
