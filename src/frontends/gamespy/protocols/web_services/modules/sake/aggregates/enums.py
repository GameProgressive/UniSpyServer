from enum import Enum

from core.contracts.web_services.sake.enums import CommandName as CommandName
from core.contracts.web_services.sake.enums import SakePlatform as SakePlatform


class SakeCode(Enum):
    SUCCESS = "Success"
    SECRET_KEY_INVALID = "SecretKeyInvalid"
    SERVICE_DISABLED = "ServiceDisabled"
    DATABASE_UNAVAILABLE = "DatabaseUnavailable"
    LOGIN_TICKET_INVALID = "LoginTicketInvalid"
    LOGIN_TICKET_EXPIRED = "LoginTicketExpired"
    TABLE_NOT_FOUND = "TableNotFound"
    RECORD_NOT_FOUND = "RecordNotFound"
    FIELD_NOT_FOUND = "FieldNotFound"
    FIELD_TYPE_INVALID = "FieldTypeInvalid"
    NO_PERMISSION = "NoPermission"
    RECORD_LIMIT_REACHED = "RecordLimitReached"
    RECORD_LOCKED = "RecordLocked"
    ALREADY_RATED = "AlreadyRated"
    NOT_RATABLE = "NotRateable"
    NOT_OWNED = "NotOwned"
    FILTER_INVALID = "FilterInvalid"
    SORT_INVALID = "SortInvalid"
    TARGET_FILTER_INVALID = "TargetFilterInvalid"


class SakeRecordType(Enum):
    BYTE = "byteValue"
    SHORT = "shortValue"
    INT = "intValue"
    INT64 = "int64Value"
    FLOAT = "floatValue"
    ASCII = "asciiStringValue"
    UNICODE = "unicodeStringValue"
    BOOL = "booleanValue"
    DATE = "dateAndTimeValue"
    BINARY = "binaryDataValue"
