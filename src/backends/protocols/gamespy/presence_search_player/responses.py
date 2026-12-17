from backends.library.abstractions.contracts import DataResponse
from core.contracts.presence_search_player.directory import DirectoryResult
from core.contracts.presence_search_player.results import (
    CheckResult,
    NewUserResult,
    NicksResult,
    OthersListResult,
    OthersResult,
    SearchResult,
    SearchUniqueResult,
    UniqueSearchResult,
    ValidResult,
)


class CheckResponse(DataResponse):
    result: CheckResult


class NewUserResponse(DataResponse):
    result: NewUserResult


class NicksResponse(DataResponse):
    result: NicksResult


class OthersResponse(DataResponse):
    result: OthersResult


class OthersListResponse(DataResponse):
    result: OthersListResult


class SearchResponse(DataResponse):
    result: SearchResult


class SearchUniqueResponse(DataResponse):
    result: SearchUniqueResult


class ValidResponse(DataResponse):
    result: ValidResult


class UniqueSearchResponse(DataResponse):
    result: UniqueSearchResult


class DirectoryResponse(DataResponse):
    result: DirectoryResult


class PMatchResponse(DataResponse):
    result: DirectoryResult


class ProfileListResponse(DataResponse):
    result: DirectoryResult
