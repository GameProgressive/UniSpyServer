"""Import a private FESL account array from stdin in a single transaction."""

import json
import sys
from typing import Annotated

import sqlalchemy as sa
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    StringConstraints,
    TypeAdapter,
)
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.protocols.electronic_arts import (
    EaFeslAccounts,
    EaFeslEntitlements,
    EaFeslGameFeatures,
    EaFeslPersonas,
)


Name = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=255, pattern=r"^[^\x00\r\n]+$"
    ),
]
Id = Annotated[int, Field(ge=0, le=4294967295)]
Value = Annotated[str, StringConstraints(pattern=r"^[^\x00\r\n]*$", max_length=4096)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)


class Persona(Record):
    profile_id: Id
    name: Name


class DateOfBirth(Record):
    day: int = Field(ge=1, le=31)
    month: int = Field(ge=1, le=12)
    year: int = Field(ge=0, le=65535)


class Feature(Record):
    game_feature_id: Name
    status: int
    entitlement_expiration_days: int
    entitlement_expiration_date: Value = ""
    message: Value = ""


class Attribute(Record):
    name: Name
    value: Value


class Entitlement(Record):
    entitlement_id: Name
    entitlement_tag: Name
    status: Name
    group_name: Name
    product_catalog: Name
    product_id: Name
    expires: bool = False
    grant_start_date: Value = ""
    grant_end_date: Value = ""
    attributes: list[Attribute] = Field(default_factory=list)


class Account(Record):
    user_id: Id
    account_profile_id: Id
    login: Name
    email: Name
    password_verifier: SecretStr = Field(min_length=1, max_length=1024, repr=False)
    display_name: Name
    country: Name
    country_description: Value = ""
    parental_email: Value = ""
    third_party_mail_flag: int = Field(default=0, ge=0, le=255)
    date_of_birth: DateOfBirth | None = None
    zip_code: Value = ""
    gender: Value = ""
    ea_mail_flag: int = Field(default=0, ge=0, le=255)
    personas: list[Persona] = Field(min_length=1)
    game_features: list[Feature] = Field(default_factory=list)
    entitlements: list[Entitlement] = Field(default_factory=list)


def seed(db: Session, accounts: list[Account]) -> None:
    for account in accounts:
        from .credentials import salt_hex

        if not salt_hex(account.password_verifier.get_secret_value()):
            raise ValueError("Invalid account verifier")
        dob = account.date_of_birth
        db.execute(
            pg.insert(EaFeslAccounts)
            .values(
                {
                    "user_id": sa.bindparam("user_id"),
                    "account_profile_id": sa.bindparam("account_profile_id"),
                    "login": sa.bindparam("login"),
                    "email": sa.bindparam("email"),
                    "password_verifier": sa.bindparam("password_verifier"),
                    "display_name": sa.bindparam("display_name"),
                    "country": sa.bindparam("country"),
                    "country_description": sa.bindparam("country_description"),
                    "parental_email": sa.bindparam("parental_email"),
                    "third_party_mail_flag": sa.bindparam("third_party_mail_flag"),
                    "dob_day": sa.bindparam("day"),
                    "dob_month": sa.bindparam("month"),
                    "dob_year": sa.bindparam("year"),
                    "zip_code": sa.bindparam("zip_code"),
                    "gender": sa.bindparam("gender"),
                    "ea_mail_flag": sa.bindparam("ea_mail_flag"),
                }
            )
            .execution_options(dml_strategy="orm"),
            {
                **account.model_dump(
                    exclude={
                        "date_of_birth",
                        "password_verifier",
                        "personas",
                        "game_features",
                        "entitlements",
                    }
                ),
                "password_verifier": (account.password_verifier.get_secret_value()),
                "day": dob.day if dob else None,
                "month": dob.month if dob else None,
                "year": dob.year if dob else None,
            },
        )
        db.execute(
            pg.insert(EaFeslPersonas)
            .values(
                {
                    "user_id": sa.bindparam("user_id"),
                    "profile_id": sa.bindparam("profile_id"),
                    "name": sa.bindparam("name"),
                }
            )
            .execution_options(dml_strategy="orm"),
            [
                {"user_id": account.user_id, **item.model_dump()}
                for item in account.personas
            ],
        )
        for feature in account.game_features:
            db.execute(
                pg.insert(EaFeslGameFeatures)
                .values(
                    {
                        "user_id": sa.bindparam("user_id"),
                        "game_feature_id": sa.bindparam("game_feature_id"),
                        "status": sa.bindparam("status"),
                        "entitlement_expiration_days": sa.bindparam(
                            "entitlement_expiration_days"
                        ),
                        "entitlement_expiration_date": sa.bindparam(
                            "entitlement_expiration_date"
                        ),
                        "message": sa.bindparam("message"),
                    }
                )
                .execution_options(dml_strategy="orm"),
                {"user_id": account.user_id, **feature.model_dump()},
            )
        for entitlement in account.entitlements:
            row = entitlement.model_dump()
            row["attributes"] = json.dumps(row["attributes"])
            db.execute(
                pg.insert(EaFeslEntitlements)
                .values(
                    {
                        "user_id": sa.bindparam("user_id"),
                        "entitlement_id": sa.bindparam("entitlement_id"),
                        "entitlement_tag": sa.bindparam("entitlement_tag"),
                        "status": sa.bindparam("status"),
                        "group_name": sa.bindparam("group_name"),
                        "product_catalog": sa.bindparam("product_catalog"),
                        "product_id": sa.bindparam("product_id"),
                        "expires": sa.bindparam("expires"),
                        "grant_start_date": sa.bindparam("grant_start_date"),
                        "grant_end_date": sa.bindparam("grant_end_date"),
                        "attributes": sa.cast(
                            sa.type_coerce(sa.bindparam("attributes"), sa.Text),
                            pg.JSONB,
                        ),
                    }
                )
                .execution_options(dml_strategy="orm"),
                {"user_id": account.user_id, **row},
            )


if __name__ == "__main__":
    limit = 8 * 1024 * 1024
    data = sys.stdin.buffer.read(limit + 1)
    if len(data) > limit:
        raise SystemExit("FESL account import exceeds 8 MiB")
    try:
        accounts = TypeAdapter(list[Account]).validate_json(data)
        with Session(get_engine()) as session, session.begin():
            seed(session, accounts)
    except (ValueError, SQLAlchemyError):
        raise SystemExit(
            "FESL import failed. Check the input, database and unique IDs."
        ) from None
