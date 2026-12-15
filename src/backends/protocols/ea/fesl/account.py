"""Account, persona, entitlement and GameSpy partner transactions."""

import os
import secrets
import string
import time

from sqlalchemy import RowMapping, text
from sqlalchemy.orm import Session

from backends.services.partner_auth import service, wire
from core.contracts.ea.frames import Frame

from . import credentials

Fields = dict[str, object]
_FAILED: Fields = {
    "localizedMessage": "Authentication is not configured.",
    "errorContainer.[]": 0,
    "errorCode": 122,
}
_AUTHENTICATED = {
    "NuGetPersonas",
    "GetSubAccounts",
    "NuLoginPersona",
    "LoginSubAccount",
    "GetAccount",
    "NuEntitleGame",
    "NuEntitleUser",
    "NuGetEntitlementCount",
    "NuGetEntitlements",
    "GameSpyPreAuth",
}


def _login(db: Session, connection_id: str, frame: Frame) -> Fields:
    pair = credentials.read(frame)
    if not pair:
        return _FAILED
    login, password = pair
    accounts = (
        db.execute(
            text("""
        SELECT a.*, (SELECT profile_id FROM ea.fesl_personas WHERE user_id=a.user_id
                     ORDER BY profile_id LIMIT 1) AS profile_id
        FROM ea.fesl_accounts a WHERE enabled AND
        (lower(login)=lower(:login) OR lower(email)=lower(:login)) LIMIT 2
    """),
            {"login": login},
        )
        .mappings()
        .all()
    )
    if len(accounts) != 1 or not credentials.verify(
        password, accounts[0]["password_verifier"]
    ):
        return _FAILED
    account = accounts[0]
    uid = account["user_id"]
    lkey = "".join(
        secrets.choice(string.ascii_letters + string.digits) for _ in range(24)
    )
    db.execute(
        text("""
        UPDATE ea.fesl_sessions SET user_id=:uid,profile_id=:pid,lkey=:lkey WHERE connection_id=:cid
    """),
        {"uid": uid, "pid": account["profile_id"], "lkey": lkey, "cid": connection_id},
    )
    fields: Fields = {
        "lkey": lkey,
        "displayName": account["display_name"],
        "userId": uid,
        "profileId": account["account_profile_id"],
        "nuid": account["email"],
    }
    if frame.get("returnEncryptedInfo").strip().lower() not in ("", "0", "false"):
        encrypted = credentials.encrypt(login, password)
        if encrypted:
            fields["encryptedLoginInfo"] = encrypted
    features = (
        db.execute(
            text("""
        SELECT * FROM ea.fesl_game_features WHERE user_id=:uid ORDER BY game_feature_id
    """),
            {"uid": uid},
        )
        .mappings()
        .all()
    )
    fields["entitledGameFeatureWrappers.[]"] = len(features)
    for i, feature in enumerate(features):
        prefix = f"entitledGameFeatureWrappers.{i}."
        fields.update(
            {
                prefix + "gameFeatureId": feature["game_feature_id"],
                prefix + "status": feature["status"],
                prefix + "entitlementExpirationDays": feature[
                    "entitlement_expiration_days"
                ],
                prefix + "entitlementExpirationDate": feature[
                    "entitlement_expiration_date"
                ],
                prefix + "message": feature["message"],
            }
        )
    return fields


def _preauth(db: Session, account: RowMapping) -> Fields:
    try:
        issuer = os.environ["UNISPY_FESL_REMOTE_AUTH_ISSUER"]
        partner_id = int(os.environ["UNISPY_FESL_GAMESPY_PARTNERID"])
        namespace_id = int(os.environ["UNISPY_FESL_GAMESPY_NAMESPACEID"])
        ttl = int(os.getenv("UNISPY_FESL_REMOTE_AUTH_TOKEN_TTL_SECS", "86400"))
    except (ValueError, KeyError):
        return _FAILED
    uid = account["user_id"]
    pid = (
        account["profile_id"]
        if account["profile_id"] is not None
        else account["account_profile_id"]
    )
    now = int(time.time())
    # Serialize capacity checks across workers and only reap our own expired grants.
    db.execute(text("SELECT pg_advisory_xact_lock(646513982104)"))
    db.execute(
        text("""
        DELETE FROM common.partner_tokens WHERE token_hash IN
        (SELECT token_hash FROM ea.fesl_grants WHERE expires_at<=:now ORDER BY expires_at LIMIT 128)
        AND expires_at<=:now
    """),
        {"now": now},
    )
    total, by_profile = db.execute(
        text("""
        SELECT count(*),count(*) FILTER (WHERE g.user_id=:uid AND g.profile_id=:pid)
        FROM ea.fesl_grants g JOIN common.partner_tokens t USING (token_hash)
        WHERE t.expires_at>:now AND NOT t.revoked
    """),
        {"now": now, "uid": uid, "pid": pid},
    ).one()
    if total >= 16384 or by_profile >= 16:
        return _FAILED
    try:
        ticket, challenge = service.issue(
            db,
            issuer=issuer,
            partner_id=partner_id,
            namespace_id=namespace_id,
            account_key=str(uid),
            profile_key=str(pid),
            nick=account["persona"] or account["display_name"],
            compact="fesl",
            ttl=ttl,
        )
    except ValueError:
        return _FAILED
    db.execute(
        text("""
        INSERT INTO ea.fesl_grants (token_hash,user_id,profile_id,expires_at)
        SELECT token_hash,:uid,:pid,expires_at FROM common.partner_tokens WHERE token_hash=:digest
    """),
        {"digest": wire.opaque_token_hash(ticket), "uid": uid, "pid": pid},
    )
    return {"challenge": challenge, "ticket": ticket}


def _entitlements(db: Session, uid: int, frame: Frame) -> Fields:
    filters = {
        "entitlementTag": "entitlement_tag",
        "groupName": "group_name",
        "productCatalog": "product_catalog",
        "productId": "product_id",
        "status": "status",
    }
    values = {
        col: frame.get(key).strip().lower()
        for key, col in filters.items()
        if frame.get(key).strip()
    }
    rows = db.execute(
        text("""
        SELECT * FROM ea.fesl_entitlements WHERE user_id=:uid ORDER BY entitlement_id
    """),
        {"uid": uid},
    ).mappings()
    matches = [
        row
        for row in rows
        if all(row[key].lower() == val for key, val in values.items())
    ]
    if frame.get("TXN") == "NuGetEntitlementCount":
        return {"entitlementCount": len(matches), "count": len(matches)}
    fields: Fields = {"entitlements.[]": len(matches)}
    for i, row in enumerate(matches):
        prefix = f"entitlements.{i}."
        fields[prefix + "entitlementId"] = row["entitlement_id"]
        fields.update({prefix + key: row[col] for key, col in filters.items()})
        fields.update(
            {
                prefix + "masterUserId": uid,
                prefix + "expires": int(row["expires"]),
                prefix + "grantStartDate": row["grant_start_date"],
                prefix + "grantEndDate": row["grant_end_date"],
                prefix + "attributes.[]": len(row["attributes"]),
            }
        )
        for j, attribute in enumerate(row["attributes"]):
            for key in ("name", "value"):
                fields[f"{prefix}attributes.{j}.{key}"] = attribute[key]
    return fields


def reply(db: Session, connection_id: str, frame: Frame) -> Fields | None:
    txn = frame.get("TXN")
    if txn in {"Login", "NuLogin"}:
        return _login(db, connection_id, frame)
    if txn not in _AUTHENTICATED:
        return None
    account = (
        db.execute(
            text("""
        SELECT a.*,s.profile_id,s.lkey,p.name AS persona FROM ea.fesl_sessions s
        JOIN ea.fesl_accounts a USING (user_id)
        LEFT JOIN ea.fesl_personas p USING (user_id,profile_id)
        WHERE connection_id=:cid AND a.enabled
    """),
            {"cid": connection_id},
        )
        .mappings()
        .first()
    )
    if account is None:
        return _FAILED
    uid = account["user_id"]
    if txn == "GameSpyPreAuth":
        return _preauth(db, account)
    if txn in {"NuGetPersonas", "GetSubAccounts"}:
        key = "personas" if txn == "NuGetPersonas" else "subAccounts"
        names = db.scalars(
            text(
                "SELECT name FROM ea.fesl_personas WHERE user_id=:uid ORDER BY profile_id"
            ),
            {"uid": uid},
        ).all()
        return {
            key + ".[]": len(names),
            **{f"{key}.{i}": f'"{name}"' for i, name in enumerate(names)},
        }
    if txn in {"NuLoginPersona", "LoginSubAccount"}:
        pid = db.scalar(
            text("""
            SELECT profile_id FROM ea.fesl_personas WHERE user_id=:uid AND lower(name)=lower(:name)
        """),
            {"uid": uid, "name": frame.get("name", frame.get("subAccount"))},
        )
        if pid is None:
            return _FAILED
        db.execute(
            text(
                "UPDATE ea.fesl_sessions SET profile_id=:pid WHERE connection_id=:cid"
            ),
            {"cid": connection_id, "pid": pid},
        )
        return {"lkey": account["lkey"], "profileId": pid, "userId": uid}
    if txn == "GetAccount":
        return {
            "parentalEmail": account["parental_email"],
            "countryCode": account["country"],
            "countryDesc": f'"{account["country_description"]}"',
            "thirdPartyMailFlag": account["third_party_mail_flag"],
            "dobDay": account["dob_day"] or "",
            "dobMonth": account["dob_month"] or "",
            "dobYear": account["dob_year"] or "",
            "name": account["display_name"],
            "email": account["email"],
            "profileID": account["account_profile_id"],
            "userId": uid,
            "zipCode": account["zip_code"],
            "gender": account["gender"],
            "eaMailFlag": account["ea_mail_flag"],
        }
    if txn in {"NuEntitleGame", "NuEntitleUser"}:
        return {
            "localizedMessage": '"The code is not valid for registering this game"',
            "errorContainer.[]": 0,
            "errorCode": 181,
        }
    return _entitlements(db, uid, frame)
