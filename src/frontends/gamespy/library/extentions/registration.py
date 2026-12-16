from .password_encoder import process_password


def registration_fields(fields: dict[str, str]) -> dict:
    """Account fields shared by GP and search-player registration."""
    return {
        "password": process_password(fields),
        "nick": fields["nick"],
        "email": fields["email"],
        "uniquenick": fields.get("uniquenick"),
        "partner_id": fields.get("partnerid", 0),
        "product_id": fields.get("productid", 0),
        "game_name": fields.get("gamename"),
        "game_port": fields.get("port"),
        "cd_key": fields.get("cdkey"),
    }
