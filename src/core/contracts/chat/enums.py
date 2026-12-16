from enum import Enum, IntEnum, StrEnum


class LoginRequestType(IntEnum):
    UNIQUE_NICK_LOGIN = 1
    NICK_AND_EMAIL_LOGIN = 2


class WhoRequestType(IntEnum):
    GET_CHANNEL_USER_INFO = 0
    GET_USER_INFO = 1


class MessageType(IntEnum):
    CHANNEL_MESSAGE = 0
    USER_MESSAGE = 1


class GetKeyRequestType(IntEnum):
    GET_CHANNEL_ALL_USER_KEY_VALUE = 0
    GET_CHANNEL_SPECIFIC_USER_KEY_VALUE = 1


class ModeOperation(StrEnum):
    ADD = "add"
    REMOVE = "remove"


class ChannelMode(StrEnum):
    PRIVATE = "private"
    SECRET = "secret"
    INVITE_ONLY = "invite_only"
    MODERATED = "moderated"
    PASSWORD_PROTECTED = "password_protected"
    USER_LIMIT = "user_limit"
    NO_EXTERNAL_MESSAGES = "no_external_messages"
    OPERATOR_ONLY_TOPIC = "operator_only_topic"
    LIMIT_OPERATORS = "limit_operators"
    QUIET = "quiet"


class ChannelMemberRole(StrEnum):
    OWNER = "owner"
    OPERATOR = "operator"
    HALF_OPERATOR = "half_operator"
    MEMBER = "member"


class ChannelMemberMode(StrEnum):
    VOICE = "voice"
    MUTED = "muted"
    BANNED = "banned"
    INVITED = "invited"
    INVISIBLE = "invisible"


class ModeRequestType(IntEnum):
    GET_CHANNEL_MODES = 0
    SET_CHANNEL_MODES = 1
    SET_CHANNEL_USER_MODES = 2


class TopicRequestType(IntEnum):
    GET_CHANNEL_TOPIC = 0
    SET_CHANNEL_TOPIC = 1


class ResponseCode(Enum):
    WELCOME = "001"
    USRIP = "302"
    WHOISUSER = "311"
    ENDOFWHO = "315"
    ENDOFWHOIS = "318"
    WHOISCHANNELS = "319"
    LISTSTART = "321"
    LIST = "322"
    LISTEND = "323"
    CHANNELMODEIS = "324"
    NOTOPIC = "331"
    TOPIC = "332"
    WHOREPLY = "352"
    NAMEREPLY = "353"
    ENDOFNAMES = "366"
    BANLIST = "367"
    ENDOFBANLIST = "368"
    GETKEY = "700"
    ENDGETKEY = "701"
    GETCKEY = "702"
    ENDGETCKEY = "703"
    GETCHANKEY = "704"
    SECUREKEY = "705"
    CDKEY = "706"
    LOGIN = "707"
    GETUDPRELAY = "712"
    PONG = "PONG"
    JOIN = "JOIN"
    KICK = "KICK"
    QUIT = "QUIT"
    PART = "PART"
    ATM = "ATM"
    UTM = "UTM"
    PRIVMSG = "PRIVMSG"
    NOTICE = "NOTICE"


# region IRC error code
class IRCErrorCode(Enum):
    NO_SUCH_NICK = "401"
    NO_SUCH_CHANNEL = "403"
    TOO_MANY_CHANNELS = "405"
    ERR_ONE_US_NICK_NAME = "432"
    NICK_NAME_IN_USE = "433"
    MORE_PARAMETERS = "461"
    NOT_REGISTERED = "451"
    USER_NOT_IN_CHANNEL = "441"
    CHANNEL_OPERATOR_REQUIRED = "482"
    CHANNEL_IS_FULL = "471"
    INVITE_ONLY_CHAN = "473"
    BANNED_FROM_CHAN = "474"
    BAD_CHANNEL_KEY = "475"
    BAD_CHAN_MASK = "476"
    LOGIN_FAILED = "708"
    NO_UNIQUE_NICK = "709"
    UNIQUE_NICK_EXPIRED = "710"
    REGISTER_NICK_FAILED = "711"


# region Peer room


class PeerRoomType(IntEnum):
    Group = 0
    Staging = 1
    Title = 2
    Normal = 3


class SearchOption(Enum):
    Channel = 0
    User = 1


class CommandName(Enum):
    LOGINPREAUTH = "LOGINPREAUTH"
    INVITE = "INVITE"
    GETUDPRELAY = "GETUDPRELAY"
    CRYPT = "CRYPT"
    CDKEY = "CDKEY"
    GETKEY = "GETKEY"
    LIST = "LIST"
    LISTLIMIT = "LISTLIMIT"
    LOGIN = "LOGIN"
    NICK = "NICK"
    PING = "PING"
    QUIT = "QUIT"
    SETKEY = "SETKEY"
    USER = "USER"
    USRIP = "USRIP"
    WHO = "WHO"
    WHOIS = "WHOIS"
    GETCHANKEY = "GETCHANKEY"
    GETCKEY = "GETCKEY"
    JOIN = "JOIN"
    KICK = "KICK"
    MODE = "MODE"
    NAMES = "NAMES"
    PART = "PART"
    SETCHANKEY = "SETCHANKEY"
    SETCKEY = "SETCKEY"
    TOPIC = "TOPIC"
    ATM = "ATM"
    NOTICE = "NOTICE"
    PRIVMSG = "PRIVMSG"
    UTM = "UTM"
    REGISTERNICK = "REGISTERNICK"
    SETGROUP = "SETGROUP"
    USERHOST = "USERHOST"
    LUSERS = "LUSERS"
    OPER = "OPER"
    KILL = "KILL"
    SETCHANPROPS = "SETCHANPROPS"
    DELCHANPROPS = "DELCHANPROPS"
    LISTCHANPROPS = "LISTCHANPROPS"
    SETUSERMODE = "SETUSERMODE"
    DELUSERMODE = "DELUSERMODE"
    LISTUSERMODES = "LISTUSERMODES"
    PONG = "PONG"
