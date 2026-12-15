import core.contracts.web_services.base as lib
from core.contracts.web_services.auth.enums import (
    CommandName,
)

NAMESPACE = "http://gamespy.net/AuthService/"

PEER_KEY_EXPONENT = "010001"

SERVER_DATA = "95980bf5011ce73f2866b995a272420c36f1e8b4ac946f0b5bfe87c9fef0811036da00cfa85e77e00af11c924d425ec06b1dd052feab1250376155272904cbf9da831b0ce3d52964424c0a426b869e2c0ad11ffa3e70496e27ea250adb707a96b3496bff190eafc0b6b9c99db75b02c2a822bb1b5b3d954e7b2c0f9b1487e3e1"

SIGNATURE_PREFIX = "0001FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF003020300C06082A864886F70D020505000410"


class RequestBase(lib.RequestBase):
    version: int
    partner_code: int
    namespace_id: int
    game_id: int | None
    command_name: CommandName


class ResultBase(lib.ResultBase):
    response_code: int = 0


class LoginResultBase(ResultBase):
    response_code: int = 0
    length: int = 303
    """
    the length of certificate tag and its childen\n
    currently hard coded, no effect on anything
    """
    user_id: int
    profile_id: int
    profile_nick: str
    unique_nick: str
    version: int
    namespace_id: int
    partner_code: int
    cdkey_hash: str | None = None
    session_token: str
    command_name: CommandName
    """
    c# version data, equal to pcm login_ticket
    """
