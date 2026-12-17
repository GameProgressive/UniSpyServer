"""Fixed credential file names shared by the installer and the application."""

from pathlib import Path

CREDENTIALS = {
    "bioware": [("nwmaster", "accounts")],
    "common": [("relay", "signing_key"), ("public_api", "service_token")],
    "dwc": [("pkmn_gts", "gen4_key"), ("pkmn_gts", "gen5_key")],
    "ea": [
        ("crysis2", "anticheat_key_hex"),
        ("crysis2", "datapatch_key_hex"),
        ("crysis2", "anticheat_salt_hex"),
        ("crysis2", "datapatch_salt_hex"),
    ],
    "ea_matchbot": [("cnc_matchbot", "cdkey"), ("cnc_matchbot", "secret_key")],
    "gamespy": [
        ("arcade", "room_key"),
        ("gamestats", "keys_file"),
        ("partner_auth", "resolver_issuer"),
        ("partner_auth", "resolver_request_key_id"),
        ("partner_auth", "resolver_request_private_key"),
        ("partner_auth", "resolver_response_key_id"),
        ("partner_auth", "resolver_response_private_key"),
    ],
    "gamespy_pcm": [("bfmc", "signing_key"), ("gpcm", "signing_key")],
    "relay": [("urs", "api_token")],
    "sce": [("mas", "users"), ("mas", "users_file"), ("sce_dnas", "master_seed_file")],
}


def read_credentials(root: Path) -> dict[str, str]:
    values = {}
    for service, fields in CREDENTIALS.items():
        for section, field in fields:
            path = root / service / f"{section}.{field}"
            if path.is_file():
                values[f"UNISPY_{section}_{field}".upper()] = path.read_text().rstrip(
                    "\r\n"
                )
    return values
