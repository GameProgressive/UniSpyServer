from frontends.verification.certificate import authenticate
from xml.etree import ElementTree as ET

from pydantic import BaseModel

import core.contracts.gamespy.brigades_requests as fnt
from core.contracts.gateway import Request
from core.contracts.soap import repeated
from frontends.library.transport.xml import credentials, operation

from ..abstractions.contracts import RequestBase


class BrigadesRequest(fnt.BrigadesRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "BrigadesRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        command = fnt.BrigadesCommand()
        if not data_dict["path"].startswith("/internal/"):
            data_dict["query"] = ""
            if data_dict["method"] == "POST":
                try:
                    decoded = operation(
                        Request.model_validate(
                            {
                                k: v
                                for k, v in data_dict.items()
                                if k in Request.model_fields
                            }
                        ).body,
                        allow_body=True,
                        limit=512 * 1024,
                    )
                except (ET.ParseError, ValueError):
                    command = fnt.BrigadesCommand(malformed=True)
                else:
                    try:
                        values = credentials(
                            decoded, "Request", "LoginCertificate", "Proof", "GameID"
                        )
                        authenticate(values)
                        fields = values.pop("request_dict")
                        for key in ("EntitlementIDs", "ExtraParams"):
                            if key in fields:
                                fields[key] = repeated(fields, key)
                        values["fields"] = fnt.BrigadeFields.model_validate(fields)
                        command = fnt.BrigadesCommand(**values)
                    except ValueError:
                        command = fnt.BrigadesCommand(
                            command_name=decoded.command_name, malformed=True
                        )
            data_dict["body"] = b""
        data_dict.update(dict(command))
        data = BrigadesRequest(**data_dict)
        return data
