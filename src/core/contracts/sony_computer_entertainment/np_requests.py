from typing import Literal

import core.contracts.gateway as gateway

from . import np_commands as commands


class RequestBase(gateway.FlatRequest, commands.Command):
    listener: Literal["NP", "NPUDP"] = "NP"


class ConnectRequest(commands.ConnectRequest, RequestBase):
    pass


class DisconnectRequest(commands.DisconnectRequest, RequestBase):
    pass


class KeepAliveRequest(commands.KeepAliveRequest, RequestBase):
    pass


class BindAddressRequest(commands.BindAddressRequest, RequestBase):
    pass


class LogoutRequest(commands.LogoutRequest, RequestBase):
    pass


class LoginRequest(commands.LoginRequest, RequestBase):
    pass


class CreateAccountRequest(commands.CreateAccountRequest, RequestBase):
    pass


class AddFriendRequest(commands.AddFriendRequest, RequestBase):
    pass


class RemoveFriendRequest(commands.RemoveFriendRequest, RequestBase):
    pass


class BlockUserRequest(commands.BlockUserRequest, RequestBase):
    pass


class UnblockUserRequest(commands.UnblockUserRequest, RequestBase):
    pass


class ListServersRequest(commands.ListServersRequest, RequestBase):
    pass


class ListWorldsRequest(commands.ListWorldsRequest, RequestBase):
    pass


class GetPeerAddressRequest(commands.GetPeerAddressRequest, RequestBase):
    pass


class GetTicketRequest(commands.GetTicketRequest, RequestBase):
    pass


class UnsupportedRequest(commands.UnsupportedRequest, RequestBase):
    pass


class InvalidRequest(commands.InvalidRequest, RequestBase):
    pass
