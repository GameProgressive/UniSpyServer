"""Read-only lookup for opaque device-encrypted account grants."""

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.gamespy import Profiles, SubProfiles, Users
from backends.services import game_auth
from core.contracts.base import ClientInfo

router = APIRouter()


class Lookup(BaseModel):
    channel: str = Field(default="", max_length=512)
    stats: bool = False
    nwn: str = Field(default="", max_length=256)
    email: str = Field(default="", max_length=512)
    nick: str = Field(default="", max_length=256)
    profile: int = Field(default=0, ge=0, lt=2**31)
    namespace: int | None = None


class EnvelopeRequest(BaseModel):
    info: ClientInfo
    data: Lookup


@router.post("/GameSpy/AccountEnvelope")
def account_envelope(request: EnvelopeRequest, response: Response):
    response.headers["Cache-Control"] = "no-store"
    key = request.data
    if key.nwn:
        from backends.protocols.bioware.neverwinter_nights_master.account import (
            configured,
        )
        from backends.library.database.protocols.bioware import (
            BiowareBiomasterAccounts as Accounts,
        )

        with Session(get_engine()) as db:
            envelope = db.scalar(
                select(Accounts.grant_envelope).where(Accounts.name == key.nwn)
            )
        if not envelope:
            entry = configured(key.nwn)
            envelope = entry[1] if entry else ""
        return {"envelopes": [envelope] if envelope else [], "remote": False}
    if key.channel:
        from backends.library.database.chat import ChatChannelCaches
        from backends.protocols.gamespy.chat.policy import policies

        with Session(get_engine()) as db:
            assigned = db.scalar(
                select(ChatChannelCaches.grant_envelope).where(
                    ChatChannelCaches.channel_name == key.channel
                )
            )
        overlay = policies.channel(key.channel)
        if "password" in overlay.fields:
            assigned = overlay.grant_envelope
        return {
            "envelopes": [assigned] if assigned else [],
            "remote": False,
        }
    if key.stats and key.profile:
        from backends.protocols.gamespy.game_status.statsmaster import profile_grants

        keys = profile_grants()
        if keys is not None:
            entry = keys.get(str(key.profile))
            return {"envelopes": [entry["envelope"]] if entry else [], "remote": False}
    query = select(Users.grant_envelope)
    if key.email:
        query = query.where(func.lower(Users.email) == key.email.lower())
    elif key.profile:
        query = query.join(Profiles, Profiles.user_id == Users.id).where(
            Profiles.id == key.profile
        )
    elif key.nick:
        query = (
            query.join(Profiles, Profiles.user_id == Users.id)
            .join(SubProfiles, SubProfiles.profile_id == Profiles.id)
            .where(func.lower(SubProfiles.unique_nick) == key.nick.lower())
        )
        if key.namespace is not None:
            query = query.where(SubProfiles.namespace_id == key.namespace)
    else:
        return {"envelopes": [], "remote": game_auth.remote()}
    with Session(get_engine()) as db:
        values = db.scalars(query.distinct().limit(8)).all()
    return {"envelopes": list(values), "remote": game_auth.remote()}
