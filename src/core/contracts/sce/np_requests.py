from typing import Literal

import core.contracts.gateway as gateway
import core.contracts.sce.np_commands as commands


class RequestBase(gateway.Request):
    command: commands.Command
    listener: Literal["NP", "NPUDP"] = "NP"


class ConnectRequest(RequestBase):
    command: commands.ConnectRequest


class DisconnectRequest(RequestBase):
    command: commands.DisconnectRequest


class KeepAliveRequest(RequestBase):
    command: commands.KeepAliveRequest


class BindAddressRequest(RequestBase):
    command: commands.BindAddressRequest


class LogoutRequest(RequestBase):
    command: commands.LogoutRequest


class LoginRequest(RequestBase):
    command: commands.LoginRequest


class CreateAccountRequest(RequestBase):
    command: commands.CreateAccountRequest


class AddFriendRequest(RequestBase):
    command: commands.AddFriendRequest


class RemoveFriendRequest(RequestBase):
    command: commands.RemoveFriendRequest


class BlockUserRequest(RequestBase):
    command: commands.BlockUserRequest


class UnblockUserRequest(RequestBase):
    command: commands.UnblockUserRequest


class ListServersRequest(RequestBase):
    command: commands.ListServersRequest


class ListWorldsRequest(RequestBase):
    command: commands.ListWorldsRequest


class GetPeerAddressRequest(RequestBase):
    command: commands.GetPeerAddressRequest


class GetTicketRequest(RequestBase):
    command: commands.GetTicketRequest


class UnsupportedRequest(RequestBase):
    command: commands.UnsupportedRequest


class InvalidRequest(RequestBase):
    command: commands.InvalidRequest
