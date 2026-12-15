"""Account, persona, entitlement and GameSpy partner transactions."""

import os
import secrets
import string
import time

from sqlalchemy import RowMapping
from sqlalchemy.orm import Session

from backends.services.partner_auth import service, wire
from core.contracts.ea.frames import Frame

from . import credentials
from . import data as storage

Fields = dict[str, object]
_FAILED: Fields = {
    "localizedMessage": "Authentication is not configured.",
    "errorContainer.[]": 0,
    "errorCode": 122,
}


def login(db: Session, connection_id: str, frame: Frame) -> Fields:
    pair = credentials.read(frame)
    if not pair:
        return _FAILED
    login, password = pair
    accounts = storage.select_fesl_personas(db, {"login": login}).mappings().all()
    if len(accounts) != 1 or not credentials.verify(
        password, accounts[0]["password_verifier"]
    ):
        return _FAILED
    account = accounts[0]
    uid = account["user_id"]
    lkey = "".join(
        secrets.choice(string.ascii_letters + string.digits) for _ in range(24)
    )
    storage.update_fesl_sessions_login(
        db,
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
    features = storage.select_fesl_game_features(db, {"uid": uid}).mappings().all()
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
    storage.select_preauth(db)
    storage.delete_partner_tokens(db, {"now": now})
    total, by_profile = storage.select_fesl_grants(
        db, {"now": now, "uid": uid, "pid": pid}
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
    storage.insert_fesl_grants(
        db, {"digest": wire.opaque_token_hash(ticket), "uid": uid, "pid": pid}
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
    rows = storage.select_fesl_entitlements(db, {"uid": uid}).mappings()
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


def preauth(db: Session, connection_id: str, frame: Frame) -> Fields:
    txn = frame.get("TXN")
    account = (
        storage.select_fesl_sessions_reply(db, {"cid": connection_id})
        .mappings()
        .first()
    )
    if account is None:
        return _FAILED
    uid = account["user_id"]
    return _preauth(db, account)


def personas(db: Session, connection_id: str, frame: Frame) -> Fields:
    txn = frame.get("TXN")
    account = (
        storage.select_fesl_sessions_reply(db, {"cid": connection_id})
        .mappings()
        .first()
    )
    if account is None:
        return _FAILED
    uid = account["user_id"]
    key = "personas" if txn == "NuGetPersonas" else "subAccounts"
    names = storage.select_fesl_personas_2(db, {"uid": uid}).all()
    return {
        key + ".[]": len(names),
        **{f"{key}.{i}": f'"{name}"' for i, name in enumerate(names)},
    }


def persona(db: Session, connection_id: str, frame: Frame) -> Fields:
    txn = frame.get("TXN")
    account = (
        storage.select_fesl_sessions_reply(db, {"cid": connection_id})
        .mappings()
        .first()
    )
    if account is None:
        return _FAILED
    uid = account["user_id"]
    pid = storage.select_fesl_personas_reply(
        db, {"uid": uid, "name": frame.get("name", frame.get("subAccount"))}
    )
    if pid is None:
        return _FAILED
    storage.update_fesl_sessions_reply(db, {"cid": connection_id, "pid": pid})
    return {"lkey": account["lkey"], "profileId": pid, "userId": uid}


def details(db: Session, connection_id: str, frame: Frame) -> Fields:
    txn = frame.get("TXN")
    account = (
        storage.select_fesl_sessions_reply(db, {"cid": connection_id})
        .mappings()
        .first()
    )
    if account is None:
        return _FAILED
    uid = account["user_id"]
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


def entitle(db: Session, connection_id: str, frame: Frame) -> Fields:
    txn = frame.get("TXN")
    account = (
        storage.select_fesl_sessions_reply(db, {"cid": connection_id})
        .mappings()
        .first()
    )
    if account is None:
        return _FAILED
    uid = account["user_id"]
    return {
        "localizedMessage": '"The code is not valid for registering this game"',
        "errorContainer.[]": 0,
        "errorCode": 181,
    }


def entitlements(db: Session, connection_id: str, frame: Frame) -> Fields:
    account = (
        storage.select_fesl_sessions_reply(db, {"cid": connection_id})
        .mappings()
        .first()
    )
    if account is None:
        return _FAILED
    uid = account["user_id"]
    return _entitlements(db, uid, frame)
