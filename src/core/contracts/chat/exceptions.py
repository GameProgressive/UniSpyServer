from core.exceptions.general import UniSpyException as ER
from core.exceptions.general import (
    UniSpyExceptionValidator,
    get_exceptions_dict,
)


class ChatException(ER):
    def __init__(self, message: str):
        self.message = message


class IRCExceptionValidator(UniSpyExceptionValidator):
    pass


class IRCException(ChatException):
    _validator = IRCExceptionValidator


class IrcChannelExceptionValidator(IRCExceptionValidator):
    channel_name: str


class IrcChannelException(IRCException):
    _validator = IrcChannelExceptionValidator

    def __init__(self, message: str, channel_name: str):
        super().__init__(message)
        self.channel_name = channel_name


class ErrOneUSNickNameException(IRCException):
    def __init__(self, message: str) -> None:
        super().__init__(message)


class LoginFailedException(IRCException):
    def __init__(
        self,
        message: str,
    ) -> None:
        super().__init__(message)


class MoreParametersException(IRCException):
    def __init__(
        self,
        message: str,
    ) -> None:
        super().__init__(message)


class NickNameInUseExceptionValidator(IRCExceptionValidator):
    old_nick: str
    new_nick: str


class NickNameInUseException(IRCException):
    old_nick: str
    new_nick: str
    _validator = NickNameInUseExceptionValidator

    def __init__(
        self,
        old_nick: str,
        new_nick: str,
        message: str,
    ) -> None:
        super().__init__(message)
        self.old_nick = old_nick
        self.new_nick = new_nick


class NoSuchNickException(IRCException):
    def __init__(self, message: str) -> None:
        super().__init__(message)


class NoUniqueNickException(IRCException):
    def __init__(self, message: str) -> None:
        super().__init__(message)


class RegisterNickFaildException(IRCException):
    def __init__(self, message: str) -> None:
        super().__init__(message)


class TooManyChannelsException(IRCException):
    def __init__(self, message: str) -> None:
        super().__init__(message)


class UniqueNickExpiredException(IRCException):
    def __init__(self, message: str) -> None:
        super().__init__(message)


class BadChannelMaskException(IrcChannelException):
    def __init__(self, message: str, channel_name: str) -> None:
        super().__init__(message, channel_name)


class BadChannelKeyException(IrcChannelException):
    def __init__(self, message: str, channel_name: str) -> None:
        super().__init__(message, channel_name)


class BannedFromChanException(IrcChannelException):
    def __init__(self, message: str, channel_name: str) -> None:
        super().__init__(message, channel_name)


class ChannelIsFullException(IrcChannelException):
    def __init__(self, message: str, channel_name: str) -> None:
        super().__init__(message, channel_name)


class InviteOnlyChanException(IrcChannelException):
    def __init__(self, message: str, channel_name: str) -> None:
        super().__init__(message, channel_name)


class NoSuchChannelException(IrcChannelException):
    def __init__(self, message: str, channel_name: str) -> None:
        super().__init__(message, channel_name)


class NotRegisteredException(IRCException):
    def __init__(self, message: str) -> None:
        super().__init__(message)


class ChannelOperatorRequiredException(IrcChannelException):
    def __init__(self, message: str, channel_name: str) -> None:
        super().__init__(message, channel_name)


class UserNotInChannelException(IrcChannelException):
    def __init__(self, message: str, channel_name: str) -> None:
        super().__init__(message, channel_name)


EXCEPTIONS = get_exceptions_dict(__name__)
