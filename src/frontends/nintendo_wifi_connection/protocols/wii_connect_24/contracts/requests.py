from pydantic import BaseModel

import core.contracts.nintendo_wifi_connection.wii_connect_24_requests as fnt

from ..abstractions.contracts import RequestBase


class WiiConnect24Request(fnt.WiiConnect24Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "WiiConnect24Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = WiiConnect24Request(**data_dict)
        from frontends.nintendo_wifi_connection.library.publication import prepare

        prepare(data)
        import re

        if data.path.startswith(("/download/", "/content/")):
            data.download = True
            data.asset_key = data.asset_key.split("/", 2)[2]
        elif match := re.fullmatch(r"/cgi-bin/([a-z]+)\.cgi", data.path):
            data.mail_action = match[1]
            if data.mail_action in ("receive", "delete"):
                receive = data.mail_action == "receive"
                value = (data.fields or {}).get("maxsize" if receive else "delnum", "")
                data.mail_limit = (
                    int(value)
                    if re.fullmatch("[0-9]{1,19}", value)
                    else (203776 if receive else 0)
                )
        return data
