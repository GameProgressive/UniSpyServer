import core.contracts.presence_search_player.exceptions as shared
from frontends.gamespy.library.abstractions.contracts import ResponseBase
from frontends.gamespy.library.exceptions.general import (
    UniSpyException,
    get_exceptions_dict,
)


class GPException(shared.GPException, UniSpyException, ResponseBase):
    def build(self) -> None:
        self.sending_buffer = f"\\error\\\\err\\{int(self.error_code)}\\fatal\\\\errmsg\\{self.message}\\final\\"


class GPParseException(shared.GPParseException, GPException):
    pass


class GPUdpLayerException(shared.GPUdpLayerException, GPException):
    pass


class GPNotLoginException(shared.GPNotLoginException, GPException):
    pass


class GPNetworkException(shared.GPNetworkException, GPException):
    pass


class GPForceDisconnectException(shared.GPForceDisconnectException, GPException):
    pass


class GPDatabaseException(shared.GPDatabaseException, GPException):
    pass


class GPConnectionCloseException(shared.GPConnectionCloseException, GPException):
    pass


class GPBadSessionKeyException(shared.GPBadSessionKeyException, GPException):
    pass


class GPAddBuddyException(shared.GPAddBuddyException, GPException):
    pass


class GPAddBuddyAlreadyException(
    shared.GPAddBuddyAlreadyException, GPAddBuddyException
):
    pass


class GPAddBuddyBadFormatException(
    shared.GPAddBuddyBadFormatException, GPAddBuddyException
):
    pass


class GPAddBuddyBadNewException(shared.GPAddBuddyBadNewException, GPAddBuddyException):
    pass


class AuthAddException(shared.AuthAddException, GPException):
    pass


class AuthAddBadFormatException(shared.AuthAddBadFormatException, AuthAddException):
    pass


class AuthAddBadSigException(shared.AuthAddBadSigException, AuthAddException):
    pass


class GPBuddyMsgException(shared.GPBuddyMsgException, GPException):
    pass


class GPBuddyMsgExtInfoNotSupportedException(
    shared.GPBuddyMsgExtInfoNotSupportedException, GPBuddyMsgException
):
    pass


class GPBuddyMsgNotBuddyException(
    shared.GPBuddyMsgNotBuddyException, GPBuddyMsgException
):
    pass


class CheckException(shared.CheckException, GPException):
    def build(self) -> None:
        self.sending_buffer = f"\\cur\\{int(self.error_code)}\\final\\"


class GPLoginException(shared.GPLoginException, GPException):
    pass


class GPLoginBadEmailException(shared.GPLoginBadEmailException, GPLoginException):
    pass


class GPLoginBadLoginTicketException(
    shared.GPLoginBadLoginTicketException, GPLoginException
):
    pass


class GPLoginBadNickException(shared.GPLoginBadNickException, GPLoginException):
    pass


class GPLoginBadPasswordException(shared.GPLoginBadPasswordException, GPLoginException):
    pass


class GPLoginBadPreAuthException(shared.GPLoginBadPreAuthException, GPLoginException):
    pass


class GPLoginBadProfileException(shared.GPLoginBadProfileException, GPLoginException):
    pass


class GPLoginBadUniquenickException(
    shared.GPLoginBadUniquenickException, GPLoginException
):
    pass


class GPLoginConnectionFailedException(
    shared.GPLoginConnectionFailedException, GPLoginException
):
    pass


class GPLoginProfileDeletedException(
    shared.GPLoginProfileDeletedException, GPLoginException
):
    pass


class GPLoginServerAuthFailedException(
    shared.GPLoginServerAuthFailedException, GPLoginException
):
    pass


class GPLoginTicketExpiredException(
    shared.GPLoginTicketExpiredException, GPLoginException
):
    pass


class GPLoginTimeOutException(shared.GPLoginTimeOutException, GPLoginException):
    pass


class GPNewProfileException(shared.GPNewProfileException, GPException):
    pass


class GPNewProfileBadNickException(
    shared.GPNewProfileBadNickException, GPNewProfileException
):
    pass


class GPNewProfileBadOldNickException(
    shared.GPNewProfileBadOldNickException, GPNewProfileException
):
    pass


class GPNewUserException(shared.GPNewUserException, GPException):
    pass


class GPNewUserBadNickException(shared.GPNewUserBadNickException, GPException):
    pass


class GPNewUserBadPasswordException(shared.GPNewUserBadPasswordException, GPException):
    pass


class GPNewUserUniquenickInUseException(
    shared.GPNewUserUniquenickInUseException, GPException
):
    pass


class GPNewUserUniquenickInvalidException(
    shared.GPNewUserUniquenickInvalidException, GPException
):
    pass


class GPStatusException(shared.GPStatusException, GPException):
    pass


class GPUpdateProfileException(shared.GPUpdateProfileException, GPException):
    pass


class GPUpdateProBadNickException(
    shared.GPUpdateProBadNickException, GPUpdateProfileException
):
    pass


class GPUpdateUIException(shared.GPUpdateUIException, GPException):
    pass


class GPUpdateUIBadEmailException(shared.GPUpdateUIBadEmailException, GPException):
    pass


EXCEPTIONS = get_exceptions_dict(__name__)
