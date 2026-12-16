from ..abstractions.contracts import (
    ResponseBase,
)
from .requests import (
    CheckRequest,
    NewUserRequest,
    NicksRequest,
    UniqueSearchRequest,
    ValidRequest,
)
from .results import (
    DirectoryResult,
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


class CheckResponse(ResponseBase):
    _result: CheckResult

    def __init__(self, result: CheckResult) -> None:
        assert isinstance(result, CheckResult)
        super().__init__(result)

    def build(self) -> None:
        if self._result.profile_id is None:
            self.sending_buffer = "\\cur\\1\\final\\"
        else:
            self.sending_buffer = f"\\cur\\0\\pid\\{self._result.profile_id}\\final\\"


class NewUserResponse(ResponseBase):
    _result: NewUserResult

    def __init__(self, result: NewUserResult) -> None:
        assert isinstance(result, NewUserResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = f"\\nur\\\\pid\\{self._result.profile_id}\\final\\"


class NicksResponse(ResponseBase):
    _result: NicksResult

    def __init__(self, result: NicksResult) -> None:
        assert isinstance(result, NicksResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = f"\\nr\\"
        for info in self._result.data:
            self.sending_buffer += f"\\nick\\{info.nick}"
            self.sending_buffer += f"\\uniquenick\\{info.uniquenick}"
        self.sending_buffer += "\\ndone\\final\\"


class OthersListResponse(ResponseBase):
    _result: OthersListResult

    def __init__(self, result: OthersListResult) -> None:
        assert isinstance(result, OthersListResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = f"\\otherslist\\"
        for info in self._result.data:
            self.sending_buffer += f"\\o\\{info.profile_id}"
            self.sending_buffer += f"\\uniquenick\\{info.unique_nick}"
        self.sending_buffer += "\\oldone\\final\\"


class OthersResponse(ResponseBase):
    _result: OthersResult

    def __init__(self, result: OthersResult) -> None:
        assert isinstance(result, OthersResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = f"\\others\\"
        for info in self._result.data:
            self.sending_buffer += f"\\o\\{info.profile_id}"
            self.sending_buffer += f"\\nick\\{info.nick}"
            self.sending_buffer += f"\\uniquenick\\{info.uniquenick}"
            self.sending_buffer += f"\\first\\{info.firstname}"
            self.sending_buffer += f"\\last\\{info.lastname}"
            self.sending_buffer += f"\\email\\{info.email}"
        self.sending_buffer += "\\odone\\final\\"


class SearchResponse(ResponseBase):
    _result: SearchResult

    def __init__(self, result: SearchResult) -> None:
        assert isinstance(result, SearchResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = "\\bsr\\"
        for info in self._result.data:
            self.sending_buffer += str(info.profile_id)
            self.sending_buffer += f"\\nick\\{info.nick}"
            self.sending_buffer += f"\\uniquenick\\{info.uniquenick}"
            self.sending_buffer += f"\\namespaceid\\{info.namespace_id}"
            self.sending_buffer += f"\\firstname\\{info.firstname}"
            self.sending_buffer += f"\\lastname\\{info.lastname}"
            self.sending_buffer += f"\\email\\{info.email}"
        self.sending_buffer += f"\\bsrdone\\\\more\\0\\final\\"


class SearchUniqueResponse(ResponseBase):
    _result: SearchUniqueResult

    def __init__(self, result: SearchUniqueResult) -> None:
        assert isinstance(result, SearchUniqueResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = "\\bsr\\"
        for info in self._result.data:
            self.sending_buffer += str(info.profile_id)
            self.sending_buffer += f"\\nick\\{info.nick}"
            self.sending_buffer += f"\\uniquenick\\{info.uniquenick}"
            self.sending_buffer += f"\\namespaceid\\{info.namespace_id}"
            self.sending_buffer += f"\\firstname\\{info.firstname}"
            self.sending_buffer += f"\\lastname\\{info.lastname}"
            self.sending_buffer += f"\\email\\{info.email}"
        self.sending_buffer += "\\bsrdone\\\\more\\0\\final\\"


class ValidResponse(ResponseBase):
    _result: ValidResult

    def __init__(self, result: ValidResult) -> None:
        assert isinstance(result, ValidResult)
        super().__init__(result)

    def build(self) -> None:
        if self._result.is_account_valid:
            self.sending_buffer = "\\vr\\1\\final\\"
        else:
            self.sending_buffer = "\\vr\\0\\final\\"


class UniqueSearchResponse(ResponseBase):
    _result: UniqueSearchResult

    def __init__(self, result: UniqueSearchResult) -> None:
        assert isinstance(result, UniqueSearchResult)
        super().__init__(result)

    def build(self) -> None:
        if self._result.is_uniquenick_exist:
            self.sending_buffer = "\\us\\1\\nick\\Choose another name\\usdone\\final\\"
        else:
            self.sending_buffer = (
                f"\\us\\1\\nick\\{self._result.preferred_nick}\\usdone\\final\\"
            )


class PMatchResponse(ResponseBase):
    _result: DirectoryResult

    def __init__(self, result: DirectoryResult) -> None:
        assert isinstance(result, DirectoryResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = (
            "".join(
                f"\\psr\\{m.profile_id}\\nick\\{m.nick}\\status\\{m.status}\\statuscode\\{m.code}"
                for m in self._result.matches
            )
            + "\\psrdone\\final\\"
        )


class ProfileListResponse(ResponseBase):
    _result: DirectoryResult

    def __init__(self, result: DirectoryResult) -> None:
        assert isinstance(result, DirectoryResult)
        super().__init__(result)

    def build(self) -> None:
        result = self._result
        if result.hidden:
            self.sending_buffer = "\\profilelist\\\\hidden\\1\\final\\"
            return
        ids = "".join(f"\\o\\{i}" for i in result.buddies)
        self.sending_buffer = (
            f"\\profilelist\\\\count\\{len(result.buddies)}{ids}\\pldone\\final\\"
        )
