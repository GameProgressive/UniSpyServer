import core.contracts.web_services.auth.requests as fnt
from frontends.gamespy.library.extentions.password_encoder import get_md5_hash
from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.protocols.web_services.abstractions.contracts import (
    RequestBase as SoapRequest,
)

from ..abstractions.contracts import (
    RequestBase,
    decrypt_rsa,
)


class LoginProfileRequest(fnt.LoginProfileRequest, RequestBase):
    @staticmethod
    def _profile_password(data: RequestBase) -> str:
        # GP stores the digest of the original bytes, not the hex ciphertext.
        try:
            raw = bytes.fromhex(decrypt_rsa(data.dict_mapping["password"]["Value"]))
            return get_md5_hash(raw.decode("utf-8")) if raw else ""
        except (ValueError, KeyError, TypeError):
            return ""

    @staticmethod
    def gs_parse(raw_request: HttpData) -> "LoginProfileRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["email"] = data.str_mapping["email"]
        data_dict["nick"] = data.str_mapping["profilenick"]
        data_dict["password"] = LoginProfileRequest._profile_password(data)

        data_dict["cdkey"] = data.str_mapping.get("cdkey")
        data = LoginProfileRequest(**data_dict)
        return data


def _provider_fields(data: SoapRequest) -> dict:
    # An unavailable provider must not receive or log any ticket or session secret.
    fields = data.request_dict
    return dict(
        raw_request=data.raw_request.model_copy(update={"body": "", "headers": {}}),
        command_name=data.command_name,
        request_dict={},
        version=fields.get("version", 1),
        partner_code=fields.get("partnercode", 0),
        namespace_id=fields.get("namespaceid", 0),
        game_id=fields.get("gameid"),
    )


class LoginPs3CertRequest(fnt.LoginPs3CertRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: HttpData) -> "LoginPs3CertRequest":
        data = SoapRequest.gs_parse(raw_request)
        ticket = data.request_dict.get("npticket", "")
        if isinstance(ticket, dict):
            ticket = ticket.get("Value", "")
        return LoginPs3CertRequest(
            **_provider_fields(data),
            ps3_cert=str(data.request_dict.get("ps3sert", "")),
            npticket=str(ticket),
        )


class LoginFacebookRequest(fnt.LoginFacebookRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: HttpData) -> "LoginFacebookRequest":
        data = SoapRequest.gs_parse(raw_request)
        fields = data.request_dict
        uid = str(fields.get("uid", "")).strip()
        valid = (
            uid.isascii()
            and uid.isdecimal()
            and len(uid) <= 20
            and 0 < int(uid) < 2**64
            and all(
                isinstance(value, str) and value.strip()
                for value in (
                    fields.get("apiKey"),
                    fields.get("sessionKey"),
                    fields.get("sessionSecret"),
                )
            )
        )
        return LoginFacebookRequest(**_provider_fields(data), valid_fields=valid)


class LoginRemoteAuthRequest(fnt.LoginRemoteAuthRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: HttpData) -> "LoginRemoteAuthRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["auth_token"] = data.str_mapping["authtoken"]
        from frontends.verification.login import partner_binding

        data_dict["challenge"] = partner_binding(
            data_dict["auth_token"], data.str_mapping["challenge"]
        )

        data = LoginRemoteAuthRequest(**data_dict)
        return data


class LoginUniqueNickRequest(fnt.LoginUniqueNickRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: HttpData) -> "LoginUniqueNickRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["uniquenick"] = data.str_mapping["uniquenick"]
        data_dict["password"] = LoginProfileRequest._profile_password(data)
        data = LoginUniqueNickRequest(**data_dict)
        return data


class CreateUserAccountRequest(fnt.CreateUserAccountRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: HttpData) -> "CreateUserAccountRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["email"] = data.str_mapping["email"]
        data_dict["nick"] = data.str_mapping["profilenick"]
        data_dict["uniquenick"] = data.str_mapping["uniquenick"]
        data_dict["password"] = LoginProfileRequest._profile_password(data)
        value = next(
            (
                str(v)
                for k, v in (raw_request.headers or {}).items()
                if k.lower() == "gameid"
            ),
            "",
        )
        data_dict["game_id"] = (
            int(value) if value.isascii() and value.isdigit() and len(value) <= 9 else 0
        )
        data = CreateUserAccountRequest(**data_dict)
        return data


if __name__ == "__main__":
    data = """<?xml version="1.0" encoding="UTF-8"?><SOAP-ENV:Envelope xmlns:SOAP-ENV="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:SOAP-ENC="http://schemas.xmlsoap.org/soap/encoding/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:ns1="http://gamespy.net/AuthService/"><SOAP-ENV:Body>
        <ns1:LoginProfileWithGameId>
            <ns1:version>1</ns1:version>
            <ns1:gameid>0</ns1:gameid>
            <ns1:partnercode>0</ns1:partnercode>
            <ns1:namespaceid>1</ns1:namespaceid>
            <ns1:email>spyguy@gamespy.com</ns1:email>
            <ns1:profilenick>spyguy</ns1:profilenick>
            <ns1:password>
                <ns1:Value>
                    00026cfb61b75553fb113e8a158a1ce8c88dcb5415a405efeeb4ba605c315bb9204c09a53e23fb63081d208f44f813f5967c4da7d85f55ef66d4d39a4c89a9800771ee4f742bb808f35bced93fe7fa289eb4bdc94a44fa6f9121ef0eba4d3827d0cacaaeafdc85b64e4d9dc34814f6d4178363303f543a2fd8d8af0030303030
                </ns1:Value>
            </ns1:password>
        </ns1:LoginProfileWithGameId>
    </SOAP-ENV:Body>
    </SOAP-ENV:Envelope>"""
    h = HttpData(path=None, headers=None, body=data)

    req = LoginProfileRequest.gs_parse(h)
