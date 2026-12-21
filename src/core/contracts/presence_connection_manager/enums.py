from enum import Enum, IntEnum, IntFlag


class BuddyMessageType(IntEnum):
    # response
    BM_MESSAGE = 1
    BM_REQUEST = 2
    BM_REPLY = 3  # only used on the backend
    BM_AUTH = 4
    BM_UTM = 5
    BM_REVOKE = 6  # remote buddy removed from local list
    BM_STATUS = 100
    BM_INVITE = 101
    BM_PING = 102

    # request
    BM_PONG = 103
    BM_KEYS_REQUEST = 104
    BM_KEYS_REPLY = 105
    BM_FILE_SEND_REQUEST = 200
    BM_FILE_SEND_REPLY = 201
    BM_FILE_BEGIN = 202
    BM_FILE_END = 203
    BM_FILE_DATA = 204
    BM_FILE_SKIP = 205
    BM_FILE_TRANSFER_THROTTLE = 206
    BM_FILE_TRANSFER_CANCEL = 207
    BM_FILE_TRANSFER_KEEP_ALIVE = 208


class DisconnectReason(IntEnum):
    NORMAL_LOGOUT = 0
    KEEP_ALIVE_FAILED = 1
    LOGIN_TIMED_OUT = 2
    INVALID_USERNAME = 3
    INVALID_PASSWORD = 4
    INVALID_LOGIN_QUERY = 5
    CREATE_FAILED_USERNAME_EXISTS = 6
    CREATE_FAILED_DATABASE_ERROR = 7
    GENERAL_ERROR = 8
    DISCONNECTED = 9
    FORCED_LOGOUT = 10
    NEW_LOGIN_DETECTED = 11
    FORCED_SERVER_SHUTDOWN = 12
    CLIENT_CHALLENGE_ALREADY_SENT = 13
    PLAYER_IS_BANNED = 14
    INVALID_PLAYER = 15
    PLAYER_IS_NOT_ACTIVATED = 16


class FireWallType(IntEnum):
    NO_FIREWALL = 0
    FIREWALL = 1


class GenderType(IntEnum):
    MALE = 0
    FEMALE = 1
    PAT = 2


class GPStatusCode(IntEnum):
    OFFLINE = 0
    ONLINE = 1
    PLAYING = 2
    STAGING = 3
    CHATTING = 4
    AWAY = 5


class LoginStatus(IntEnum):
    CONNECTED = 0
    PROCESSING = 1
    COMPLETED = 2
    DISCONNECTED = 3


class LoginType(IntEnum):
    NICK_EMAIL = 0
    UNIQUENICK_NAMESPACE_ID = 1
    AUTH_TOKEN = 2


class QuietModeType(IntFlag):
    SILENCE_NONE = 0x00000000
    SILENCE_MESSAGE = 0x00000001
    SILENCE_UTMS = 0x00000002
    SILENCE_LIST = 0x00000004
    SILENCE_ALL = 0xFFFFFFFF


class SdkRevisionType(IntEnum):
    UNKNOWN = 0
    GPINEW_AUTH_NOTIFICATION = 1
    GPINEW_REVOKE_NOTIFICATION = 2
    GPINEW_STATUS_NOTIFICATION = 4
    GPINEW_LIST_RETRIEVAL_ON_LOGIN = 8
    GPIREMOTE_AUTH_IDS_NOTIFICATION = 16
    GPINEW_CD_KEY_REGISTRATION = 32


class GPBasic(IntEnum):
    # Global States
    INFO_CACHING = 0x0100
    SIMULATION = 0x0101
    INFO_CACHING_BUDDY_AND_BLOCK_ONLY = 0x0102

    # Blocking
    BLOCKING = 1
    NON_BLOCKING = 0

    # Firewall
    FIREWALL = 1
    NO_FIREWALL = 0

    # Check Cache
    CHECK_CACHE = 1
    DONT_CHECK_CACHE = 0

    # Is Valid Email
    EMAIL_VALID = 1
    EMAIL_INVALID = 0

    # Fatal Error
    FATAL = 1
    NON_FATAL = 0

    # Sex
    MALE = 0x0500
    FEMALE = 0x0501
    PAT = 0x0502

    # Profile Search
    MORE = 0x0600
    DONE = 0x0601

    # Set Info
    NICK = 0x0700
    UNIQUENICK = 0x0701
    EMAIL = 0x0702
    PASSWORD = 0x0703
    FIRST_NAME = 0x0704
    LAST_NAME = 0x0705
    ICQ_UIN = 0x0706
    HOME_PAGE = 0x0707
    ZIP_CODE = 0x0708
    COUNTRY_CODE = 0x0709
    BIRTHDAY = 0x070A
    SEX = 0x070B
    CPU_BRAND = 0x070C
    CPU_SPEED = 0x070D
    MEMORY = 0x070E
    VIDEO_CARD1_STRING = 0x070F
    VIDEO_CARD1_RAM = 0x0710
    VIDEO_CARD2_STRING = 0x0711
    VIDEO_CARD2_RAM = 0x0712
    CONNECTION_ID = 0x0713
    CONNECTION_SPEED = 0x0714
    HAS_NETWORK = 0x0715
    OS_STRING = 0x0716
    AIM_NAME = 0x0717
    PIC = 0x0718
    OCCUPATION_ID = 0x0719
    INDUSTRY_ID = 0x071A
    INCOME_ID = 0x071B
    MARRIED_ID = 0x071C
    CHILD_COUNT = 0x071D
    INTEREST1 = 0x071E

    # New Profile
    REPLACE = 1
    DONT_REPLACE = 0

    # Is Connected
    CONNECTED = 1
    NOT_CONNECTED = 0

    # Public mask
    MASK_NONE = 0x00000000
    MASK_HOMEPAGE = 0x00000001
    MASK_ZIPCODE = 0x00000002
    MASK_COUNTRYCODE = 0x00000004
    MASK_BIRTHDAY = 0x00000008
    MASK_SEX = 0x00000010
    MASK_EMAIL = 0x00000020
    MASK_ALL = 0xFFFFFFFF

    # Session flags
    SESS_IS_CLOSED = 0x00000001
    SESS_IS_OPEN = 0x00000002
    SESS_HAS_PASSWORD = 0x00000004
    SESS_IS_BEHIND_NAT = 0x00000008
    SESS_IS_RANKED = 0x00000010

    # CPU Brand ID
    INTEL = 1
    AMD = 2
    CYRIX = 3
    MOTOROLA = 4
    ALPHA = 5

    # Connection ID
    MODEM = 1
    ISDN = 2
    CABLE_MODEM = 3
    DSL = 4
    SATELLITE = 5
    ETHERNET = 6
    WIRELESS = 7

    # Transfer callback type
    TRANSFER_SEND_REQUEST = 0x800
    TRANSFER_ACCEPTED = 0x801
    TRANSFER_REJECTED = 0x802
    TRANSFER_NOT_ACCEPTING = 0x803
    TRANSFER_NO_CONNECTION = 0x804
    TRANSFER_DONE = 0x805
    TRANSFER_CANCELLED = 0x806
    TRANSFER_LOST_CONNECTION = 0x807
    TRANSFER_ERROR = 0x808
    TRANSFER_THROTTLE = 0x809
    FILE_BEGIN = 0x80A
    FILE_PROGRESS = 0x80B
    FILE_END = 0x80C


class GPPartnerId(IntEnum):
    GAMESPY = 0
    IGN = 10


class PublicMasks(IntEnum):
    NONE = 0x00000000
    HOMEPAGE = 0x00000001
    ZIP_CODE = 0x00000002
    COUNTRY_CODE = 0x00000004
    BIRTHDAY = 0x00000008
    SEX = 0x00000010
    EMAIL = 0x00000020
    FRIENDS = 0x00000040
    ALL = 0xFFFFFFFF


class CommandName(Enum):
    BM = "bm"
    QUIET = "quiet"
    REVOKE = "revoke"
    DELPROFILE = "delprofile"
    PINVITE = "pinvite"
    UPDATEUI = "updateui"
    KA = "ka"
    LOGIN = "login"
    LOGOUT = "logout"
    NEWUSER = "newuser"
    ADDBLOCK = "addblock"
    REMOVEBLOCK = "removeblock"
    ADDBUDDY = "addbuddy"
    AUTHADD = "authadd"
    DELBUDDY = "delbuddy"
    GETPROFILE = "getprofile"
    NEWPROFILE = "newprofile"
    REGISTERCDKEY = "registercdkey"
    REGISTERNICK = "registernick"
    UPDATEPRO = "updatepro"
    STATUS = "status"
    STATUSINFO = "statusinfo"
    INVITETO = "inviteto"
    PEER_AUTH = "auth"


class FriendRequestStatus(IntEnum):
    PENDING = 0
    ACCEPTED = 1
    REJECTED = 2


if __name__ == "__main__":
    pass
