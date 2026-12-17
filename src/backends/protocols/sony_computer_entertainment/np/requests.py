from fastapi import HTTPException

import backends.library.abstractions.contracts as lib
import core.contracts.sony_computer_entertainment.np_commands as commands
import core.contracts.sony_computer_entertainment.np_requests as fnt
from backends.library.abstractions.rest import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.RequestBase

    def check(self) -> None:
        packet = self.data
        validate_packet(packet.listener, packet)
        if packet.body or packet.command.operation != commands.identify(
            packet.method, packet.path, packet.command
        ):
            raise HTTPException(400, "Command does not match request")


class ConnectRequest(RequestBase):
    data: fnt.ConnectRequest


class DisconnectRequest(RequestBase):
    data: fnt.DisconnectRequest


class KeepAliveRequest(RequestBase):
    data: fnt.KeepAliveRequest


class BindAddressRequest(RequestBase):
    data: fnt.BindAddressRequest


class LogoutRequest(RequestBase):
    data: fnt.LogoutRequest


class LoginRequest(RequestBase):
    data: fnt.LoginRequest


class CreateAccountRequest(RequestBase):
    data: fnt.CreateAccountRequest


class AddFriendRequest(RequestBase):
    data: fnt.AddFriendRequest


class RemoveFriendRequest(RequestBase):
    data: fnt.RemoveFriendRequest


class BlockUserRequest(RequestBase):
    data: fnt.BlockUserRequest


class UnblockUserRequest(RequestBase):
    data: fnt.UnblockUserRequest


class ListServersRequest(RequestBase):
    data: fnt.ListServersRequest


class ListWorldsRequest(RequestBase):
    data: fnt.ListWorldsRequest


class GetPeerAddressRequest(RequestBase):
    data: fnt.GetPeerAddressRequest


class GetTicketRequest(RequestBase):
    data: fnt.GetTicketRequest


class UnsupportedRequest(RequestBase):
    data: fnt.UnsupportedRequest


class InvalidRequest(RequestBase):
    data: fnt.InvalidRequest
