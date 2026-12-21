"""The two ends of UniSpy's transport must agree without importing each other."""

from uuid import uuid4

import pytest
from backends.services.dpop import verify
from frontends.library.network.device_proof import load_device_key, sign

TARGET = "https://cluster.example/services/register"


def test_signatures_survive_restart_but_proofs_are_unique(tmp_path):
    key = load_device_key(tmp_path)
    first = sign(key, TARGET, token="grant")
    second = sign(load_device_key(tmp_path), TARGET, token="grant")
    thumbprint, proof_id = verify(first, TARGET, token="grant")
    renewed, another = verify(second, TARGET, token="grant")
    assert thumbprint == renewed and proof_id != another
    other = sign(load_device_key(tmp_path / "other"), TARGET, token="grant")
    assert verify(other, TARGET, token="grant")[0] != thumbprint


def test_socket_challenge_and_token_are_bound(tmp_path):
    key = load_device_key(tmp_path)
    nonce = str(uuid4())
    proof = sign(key, TARGET + "?server_id=1", token="grant", nonce=nonce, method="GET")
    expected = dict(target=TARGET, method="GET", nonce=nonce, token="grant")
    verify(proof, **expected)
    for bad in (
        dict(target=TARGET + "/other"),
        dict(method="POST"),
        dict(nonce="wrong"),
        dict(token="other"),
    ):
        with pytest.raises(ValueError):
            verify(proof, **(expected | bad))
