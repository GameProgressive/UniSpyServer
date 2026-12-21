import hashlib

from core.contracts.presence_connection_manager.enums import (
    GPPartnerId,
    LoginType,
)


def generate_proof(
    userData: str,
    loginType: LoginType,
    partnerID: int,
    challenge1: str,
    challenge2: str,
    password_hash: str,
):
    temp_user_data = userData

    if partnerID is not None:
        if partnerID != GPPartnerId.GAMESPY.value and loginType != LoginType.AUTH_TOKEN:
            temp_user_data = f"{partnerID}@{userData}"

    data_to_hash = f"{password_hash} {' ' * 47}{temp_user_data}{challenge1}{challenge2}{password_hash}"
    hash_hex = hashlib.md5(data_to_hash.encode()).hexdigest()
    return hash_hex


def prepare_login(req) -> str:
    from .local import credential
    from .operations import gp_login

    partner = req.type == LoginType.AUTH_TOKEN
    secret = credential("partner" if partner else "gpcm", req.user_data)
    req.local_candidate = ""
    req.platform_code = ""
    if not partner:
        code = credential("unispynet", req.user_data)
        if code and code.isascii() and code.isdigit() and len(code) == 6:
            digest = hashlib.md5(code.encode(), usedforsecurity=False).hexdigest()
            proof = gp_login(
                req.user_data,
                int(req.type),
                req.partner_id,
                req.user_challenge,
                req.server_challenge,
                req.response,
                digest,
            )
            if proof:
                req.platform_code = code
                return proof
    if secret:
        proof = gp_login(
            req.user_data,
            int(req.type),
            req.partner_id,
            req.user_challenge,
            req.server_challenge,
            req.response,
            secret,
        )
        if proof:
            req.local_candidate = (
                partner_binding(req.user_data, secret) if partner else secret
            )
            return proof
    return ""


def partner_binding(token: str, challenge: str) -> str:
    """Release the device's grant only after a matching wire challenge."""
    from hmac import compare_digest
    from .local import credential

    expected = credential("partner", token)
    if not expected or not compare_digest(expected.encode(), challenge.encode()):
        return ""
    return credential("partner_grant", token) or expected
