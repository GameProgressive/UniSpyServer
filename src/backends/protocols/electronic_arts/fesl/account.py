"""Account, persona, entitlement and GameSpy partner transactions."""

import time

from sqlalchemy import RowMapping
from sqlalchemy.orm import Session

from backends.services import game_auth, client_sessions
from backends.services.account_grants import owns
from backends.services.partner_auth import service, wire
from core.contracts.electronic_arts.fesl_commands import Command
from core.settings import runtime_options

from . import data as storage

Fields = dict[str, object]
_FAILED: Fields = {"failure": "authentication"}


def login_envelope(db: Session, name: str) -> str:
    if game_auth.remote():
        return "remote"
    rows = storage.select_fesl_personas(db, {"login": name}).mappings().all()
    return rows[0]["grant_envelope"] if len(rows) == 1 else ""


def login(db: Session, connection_id: str, command: Command, lkey: str) -> Fields:
    login, credential = command.account_name, command.credential
    state = client_sessions.current.get()
    if game_auth.remote() and state:
        credential = state["info"].get("authenticator")
    if not login:
        return _FAILED
    accounts = storage.select_fesl_personas(db, {"login": login}).mappings().all()
    if len(accounts) > 1:
        return _FAILED
    stored = accounts[0]["account_grant"] if accounts else ""
    if accounts and (
        client_sessions.linked(db, "fesl", accounts[0]["user_id"])
        or game_auth.matches_marker(stored)
    ):
        pass
    elif not credential:
        return _FAILED
    elif game_auth.remote():
        if accounts and not stored.startswith(game_auth.PREFIX):
            return _FAILED
        verified = game_auth.redeem(login, "code", credential, stored)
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
        or not owns(credential, stored)
    ):
        return _FAILED
    account = accounts[0]
    uid = account["user_id"]
    if not lkey:
        return _FAILED
    client_sessions.opened(db, account["profile_id"], domain="fesl", account=uid)
    client_sessions.offer(db, lkey)
    storage.update_fesl_sessions_login(
        db,
        {"uid": uid, "pid": account["profile_id"], "lkey": lkey, "cid": connection_id},
    )
    fields: Fields = {
        "lkey": lkey,
        "display_name": account["display_name"],
        "user_id": uid,
        "profile_id": account["account_profile_id"],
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
    client_sessions.select_persona(
        db,
        issuer,
        partner_id,
        namespace_id,
        uid,
        pid,
        account["persona"] or account["display_name"],
    )
    client_sessions.offer(db, ticket)
    return {"ticket": ticket}


def _entitlements(db: Session, uid: int, command: Command) -> Fields:
    filters = (
        "entitlement_tag",
        "group_name",
        "product_catalog",
        "product_id",
        "status",
    )
    values = command.filters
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
                    *filters,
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
    db: Session, connection_id: str, command: Command, grant: str, token: str
) -> Fields:
    account = (
        storage.select_fesl_sessions_reply(db, {"cid": connection_id})
        .mappings()
        .first()
    )
    if account is None:
        return _FAILED
    if client_sessions.current.get() and not client_sessions.linked(
        db, "fesl", account["user_id"]
    ):
        return _FAILED
    return _preauth(db, account, grant, token)


def personas(db: Session, connection_id: str, command: Command) -> Fields:
    account = (
        storage.select_fesl_sessions_reply(db, {"cid": connection_id})
        .mappings()
        .first()
    )
    if account is None:
        return _FAILED
    uid = account["user_id"]
    names = storage.select_fesl_personas_2(db, {"uid": uid}).all()
    return {"names": [name for (name,) in names]}


def persona(db: Session, connection_id: str, command: Command) -> Fields:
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
            "name": command.account_name,
        },
    )
    if pid is None:
        return _FAILED
    storage.update_fesl_sessions_reply(db, {"cid": connection_id, "pid": pid})
    return {"lkey": account["lkey"], "profile_id": pid, "user_id": uid}


def details(db: Session, connection_id: str, command: Command) -> Fields:
    account = (
        storage.select_fesl_sessions_reply(db, {"cid": connection_id})
        .mappings()
        .first()
    )
    if account is None:
        return _FAILED
    uid = account["user_id"]
    return {
        "parental_email": account["parental_email"],
        "country_code": account["country"],
        "country_desc": account["country_description"],
        "third_party_mail_flag": account["third_party_mail_flag"],
        "dob_day": account["dob_day"] or "",
        "dob_month": account["dob_month"] or "",
        "dob_year": account["dob_year"] or "",
        "name": account["display_name"],
        "email": account["email"],
        "account_profile_id": account["account_profile_id"],
        "user_id": uid,
        "zip_code": account["zip_code"],
        "gender": account["gender"],
        "ea_mail_flag": account["ea_mail_flag"],
    }


def entitle(db: Session, connection_id: str, command: Command) -> Fields:
    account = (
        storage.select_fesl_sessions_reply(db, {"cid": connection_id})
        .mappings()
        .first()
    )
    if account is None:
        return _FAILED
    return {"failure": "invalid_entitlement"}


def entitlements(db: Session, connection_id: str, command: Command) -> Fields:
    account = (
        storage.select_fesl_sessions_reply(db, {"cid": connection_id})
        .mappings()
        .first()
    )
    if account is None:
        return _FAILED
    uid = account["user_id"]
    return _entitlements(db, uid, command)
