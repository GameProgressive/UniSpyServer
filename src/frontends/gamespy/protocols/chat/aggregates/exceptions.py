import core.contracts.chat.exceptions as shared
from core.contracts.chat.exceptions import ChatException as ChatException
from core.contracts.chat.exceptions import (
    IrcChannelExceptionValidator as IrcChannelExceptionValidator,
)
from core.contracts.chat.exceptions import (
    NickNameInUseExceptionValidator as NickNameInUseExceptionValidator,
)
from frontends.gamespy.library.abstractions.contracts import ResponseBase
from frontends.gamespy.library.exceptions.general import (
    get_exceptions_dict,
)

from ..abstractions.contracts import SERVER_DOMAIN


class IRCException(shared.IRCException, ChatException, ResponseBase):
    def build(self):
        if type(self) is IRCException:
            self.sending_buffer = self.message.encode()
            return
        self.sending_buffer = f":{SERVER_DOMAIN} {self.error_code.value}\r\n"


class IrcChannelException(shared.IrcChannelException, IRCException):
    recipient = "*"

    def build(self):
        self.sending_buffer = (
            f":{SERVER_DOMAIN} {self.error_code.value} {self.recipient} "
            f"{self.channel_name} :{self.message}\r\n"
        )


class NotRegisteredException(shared.NotRegisteredException, IRCException):
    def build(self):
        self.sending_buffer = (
            f":{SERVER_DOMAIN} {self.error_code.value} * :{self.message}\r\n"
        )


class ChannelOperatorRequiredException(
    shared.ChannelOperatorRequiredException, IrcChannelException
):
    pass


class UserNotInChannelException(shared.UserNotInChannelException, IrcChannelException):
    target_nick = "*"

    def build(self):
        self.sending_buffer = (
            f":{SERVER_DOMAIN} {self.error_code.value} {self.recipient} "
            f"{self.target_nick} {self.channel_name} :{self.message}\r\n"
        )


class ErrOneUSNickNameException(shared.ErrOneUSNickNameException, IRCException):
    pass


class LoginFailedException(shared.LoginFailedException, IRCException):
    pass


class MoreParametersException(shared.MoreParametersException, IRCException):
    def __init__(self, message: str, command: str = "*"):
        super().__init__(message)
        self.command = command

    def build(self):
        self.sending_buffer = f":{SERVER_DOMAIN} {self.error_code.value} * {self.command} :{self.message}\r\n"


class NickNameInUseException(shared.NickNameInUseException, IRCException):
    def build(self):
        self.sending_buffer = f":{SERVER_DOMAIN} {self.error_code.value} {self.old_nick} {self.new_nick}\r\n"


class NoSuchNickException(shared.NoSuchNickException, IRCException):
    pass


class NoUniqueNickException(shared.NoUniqueNickException, IRCException):
    pass


class RegisterNickFaildException(shared.RegisterNickFaildException, IRCException):
    pass


class TooManyChannelsException(shared.TooManyChannelsException, IRCException):
    recipient = "*"

    def build(self):
        self.sending_buffer = (
            f":{SERVER_DOMAIN} 405 {self.recipient} {self.message}\r\n"
        )


class UniqueNickExpiredException(shared.UniqueNickExpiredException, IRCException):
    pass


class BadChannelMaskException(shared.BadChannelMaskException, IrcChannelException):
    pass


class BadChannelKeyException(shared.BadChannelKeyException, IrcChannelException):
    pass


class BannedFromChanException(shared.BannedFromChanException, IrcChannelException):
    pass


class ChannelIsFullException(shared.ChannelIsFullException, IrcChannelException):
    pass


class InviteOnlyChanException(shared.InviteOnlyChanException, IrcChannelException):
    pass


class NoSuchChannelException(shared.NoSuchChannelException, IrcChannelException):
    pass


EXCEPTIONS = get_exceptions_dict(__name__)
