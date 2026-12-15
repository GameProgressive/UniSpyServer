"""Build the JSON body of internal HTTP requests at the frontend boundary."""

from uuid import UUID

import core.contracts.base as core


def request_body(info: core.ClientInfo, data: dict) -> dict:
    return {"info": info.model_dump(mode="json"), "data": data}


def bind_sender(send, server_id: UUID, client_ip: str, client_port: int):
    info = core.ClientInfo(
        server_id=server_id, client_ip=client_ip, client_port=client_port
    )

    def post(path: str, fields: dict):
        data = fields.copy()
        data.pop("client_ip", None)
        data.pop("client_port", None)
        if "data" in data:
            data["command"] = data.pop("data")
        return send(path, request_body(info, data))

    return post
