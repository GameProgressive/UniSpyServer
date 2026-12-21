"""Account, persona, entitlement and GameSpy partner transactions."""

import time

from sqlalchemy import RowMapping
from sqlalchemy.orm import Session

from backends.services import game_auth
from backends.services.account_grants import owns
from backends.services.partner_auth import service, wire
from core.contracts.electronic_arts.frames import Frame
from core.settings import runtime_options

from . import data as storage

Fields = dict[str, object]
_FAILED: Fields = {
    "localizedMessage": "Authentication is not configured.",
    "errorCode": 122,
}


def login_envelope(db: Session, name: str) -> str:
    if game_auth.remote():
        return "remote"
    rows = storage.select_fesl_personas(db, {"login": name}).mappings().all()
    return rows[0]["grant_envelope"] if len(rows) == 1 else ""


def login(db: Session, connection_id: str, frame: Frame, lkey: str) -> Fields:
    login, password = frame.fields.get("name", ""), frame.fields.get("password", "")
    if not login or not password:
        return _FAILED
    accounts = storage.select_fesl_personas(db, {"login": login}).mappings().all()
    if len(accounts) > 1:
        return _FAILED
    stored = accounts[0]["account_grant"] if accounts else ""
    if game_auth.remote():
        if accounts and not stored.startswith(game_auth.PREFIX):
            return _FAILED
        verified = game_auth.redeem(login, "code", password, stored)
        if not verified:
            return _FAILED
        if not accounts:
            name = verified["username"]
            email = login.lower() if "@" in login else name + "@unispy.invalid"
            if not storage.create_linked_account(
                name, email, game_auth.marker(verified["account_id"]), db
            ):
                return _FAILED
            accounts = (
                storage.select_fesl_personas(db, {"login": name}).mappings().all()
            )
            if len(accounts) != 1:
                return _FAILED
    elif (
        not accounts
        or not game_auth.allows_password(stored)
        or not owns(password, stored)
    ):
        return _FAILED
    account = accounts[0]
    uid = account["user_id"]
    if not lkey:
        return _FAILED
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
    features = storage.select_fesl_game_features(db, {"uid": uid}).mappings().all()
    fields["features"] = [
        {
            key: row[key]
            for key in (
                "game_feature_id",
                "status",
                "entitlement_expiration_days",
                "entitlement_expiration_date",
                "message",
            )
        }
        for row in features
    ]
    return fields


def _preauth(db: Session, account: RowMapping, grant: str, token: str) -> Fields:
    try:
        issuer = runtime_options["UNISPY_FESL_REMOTE_AUTH_ISSUER"]
        partner_id = int(runtime_options["UNISPY_FESL_GAMESPY_PARTNERID"])
        namespace_id = int(runtime_options["UNISPY_FESL_GAMESPY_NAMESPACEID"])
        ttl = int(
            runtime_options.get("UNISPY_FESL_REMOTE_AUTH_TOKEN_TTL_SECS", "86400")
        )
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
        ticket, _ = service.issue(
            db,
            issuer=issuer,
            partner_id=partner_id,
            namespace_id=namespace_id,
            account_key=str(uid),
            profile_key=str(pid),
            nick=account["persona"] or account["display_name"],
            prepared_token=token,
            binding=grant,
            ttl=ttl,
        )
    except ValueError:
        return _FAILED
    storage.insert_fesl_grants(
        db, {"digest": wire.opaque_token_hash(ticket), "uid": uid, "pid": pid}
    )
    return {"ticket": ticket}


def _entitlements(db: Session, uid: int, frame: Frame) -> Fields:
    filters = {
        "entitlementTag": "entitlement_tag",
        "groupName": "group_name",
        "productCatalog": "product_catalog",
        "productId": "product_id",
        "status": "status",
    }
    values = {
        col: frame.fields.get(key, "").strip().lower()
        for key, col in filters.items()
        if frame.fields.get(key, "").strip()
    }
    rows = storage.select_fesl_entitlements(db, {"uid": uid}).mappings()
    matches = [
        row
        for row in rows
        if all(row[key].lower() == val for key, val in values.items())
    ]
    return {
        "matches": [
            {
                k: r[k]
                for k in (
                    *filters.values(),
                    "entitlement_id",
                    "expires",
                    "grant_start_date",
                    "grant_end_date",
                    "attributes",
                )
            }
            for r in matches
        ],
        "uid": uid,
    }


def preauth(
    db: Session, connection_id: str, frame: Frame, grant: str, token: str
) -> Fields:
    account = (
        storage.select_fesl_sessions_reply(db, {"cid": connection_id})
        .mappings()
        .first()
    )
    if account is None:
        return _FAILED
    return _preauth(db, account, grant, token)


def personas(db: Session, connection_id: str, frame: Frame) -> Fields:
    account = (
        storage.select_fesl_sessions_reply(db, {"cid": connection_id})
        .mappings()
        .first()
    )
    if account is None:
        return _FAILED
    uid = account["user_id"]
    names = storage.select_fesl_personas_2(db, {"uid": uid}).all()
    return {"names": [name for name, in names]}


def persona(db: Session, connection_id: str, frame: Frame) -> Fields:
    account = (
        storage.select_fesl_sessions_reply(db, {"cid": connection_id})
        .mappings()
        .first()
    )
    if account is None:
        return _FAILED
    uid = account["user_id"]
    pid = storage.select_fesl_personas_reply(
        db,
        {
            "uid": uid,
            "name": frame.fields.get("name", frame.fields.get("subAccount", "")),
        },
    )
    if pid is None:
        return _FAILED
    storage.update_fesl_sessions_reply(db, {"cid": connection_id, "pid": pid})
    return {"lkey": account["lkey"], "profileId": pid, "userId": uid}


def details(db: Session, connection_id: str, frame: Frame) -> Fields:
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
        "countryDesc": account["country_description"],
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
    account = (
        storage.select_fesl_sessions_reply(db, {"cid": connection_id})
        .mappings()
        .first()
    )
    if account is None:
        return _FAILED
    return {
        "localizedMessage": '"The code is not valid for registering this game"',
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
