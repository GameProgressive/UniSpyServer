from enum import Enum


class SakePlatform(Enum):
    """
    determine different platform
    """

    Windows = "WINDOWS"
    Unity = "UNITY"


class CommandName(Enum):
    CREATE_RECORD = "CreateRecord"
    GET_MY_RECORD = "GetMyRecords"
    SEARCH_FOR_RECORD = "SearchForRecords"
    GET_SPECIFIC_RECORD = "GetSpecificRecords"
    GET_RANDOM_RECORD = "GetRandomRecords"
    GET_RAMDOM_RECORD = GET_RANDOM_RECORD  # Legacy spelling
    GET_RECORD_LIMIT = "GetRecordLimit"
    RATE_RECORD = "RateRecord"
    DELETE_RECORD = "DeleteRecord"
    UPDATE_RECORD = "UpdateRecord"
    GET_RECORD_COUNT = "GetRecordCount"
