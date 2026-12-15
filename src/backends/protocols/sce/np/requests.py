from typing import Literal

from fastapi import HTTPException

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request
from core.contracts.sce import np_commands as api


class Packet(Request):
    data: api.Command
    listener: Literal["NP", "NPUDP"] = "NP"

    def check(self) -> None:
        validate_packet(self.listener, self)
        if self.body or self.data.operation != api.identify(
            self.method, self.path, self.data
        ):
            raise HTTPException(400, "Command does not match request")


class ConnectRequest(Packet):
    data: api.ConnectRequest


class DisconnectRequest(Packet):
    data: api.DisconnectRequest


class KeepAliveRequest(Packet):
    data: api.KeepAliveRequest


class BindAddressRequest(Packet):
    data: api.BindAddressRequest


class LogoutRequest(Packet):
    data: api.LogoutRequest


class LoginRequest(Packet):
    data: api.LoginRequest


class CreateAccountRequest(Packet):
    data: api.CreateAccountRequest


class AddFriendRequest(Packet):
    data: api.AddFriendRequest


class RemoveFriendRequest(Packet):
    data: api.RemoveFriendRequest


class BlockUserRequest(Packet):
    data: api.BlockUserRequest


class UnblockUserRequest(Packet):
    data: api.UnblockUserRequest


class ListServersRequest(Packet):
    data: api.ListServersRequest


class ListWorldsRequest(Packet):
    data: api.ListWorldsRequest


class GetPeerAddressRequest(Packet):
    data: api.GetPeerAddressRequest


class GetTicketRequest(Packet):
    data: api.GetTicketRequest


class UnsupportedRequest(Packet):
    data: api.UnsupportedRequest


class InvalidRequest(Packet):
    data: api.InvalidRequest
