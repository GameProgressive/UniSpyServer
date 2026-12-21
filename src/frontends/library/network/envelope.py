"""Build the JSON body of internal HTTP requests at the frontend boundary."""

from uuid import UUID, uuid4

import core.contracts.base as core


def request_body(info: core.ClientInfo, data: dict) -> dict:
    return {"info": info.model_dump(mode="json", exclude_none=True), "data": data}


def bind_sender(send, server_id: UUID, client_ip: str, client_port: int):
    info = core.ClientInfo(
        connection_id=uuid4(),
        server_id=server_id,
        client_ip=client_ip,
        client_port=client_port,
    )

    def post(path: str, fields: dict):
        data = fields.copy()
        data.pop("client_ip", None)
        data.pop("client_port", None)
        envelope = request_body(info, data)
        if data.get("listener") in ("Arcade", "PublicAPI", "NWMaster"):
            from frontends.verification.accounts import prepare_packet

            prepare_packet(envelope["info"], data)
        result = send(path, envelope)
        sent = envelope["info"]
        if sent.get("client_session_id"):
            info.client_session_id = UUID(sent["client_session_id"])
            info.client_session_token = sent["client_session_token"]
        else:
            info.client_session_id = None
            info.client_session_token = None
        return result

    return post


def service_body(config, data: dict) -> dict:
    return request_body(
        core.ClientInfo(
            server_id=config.server_id,
            client_ip=config.listening_address,
            client_port=config.listening_port,
        ),
        data,
    )


def client_body(connection, data: dict) -> dict:
    return request_body(
        core.ClientInfo(
            server_id=connection.unispy_param.config.server_id,
            client_ip=connection.remote_ip,
            client_port=connection.remote_port,
        ),
        data,
    )
