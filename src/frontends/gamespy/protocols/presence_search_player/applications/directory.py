from core.contracts.presence_search_player.directory import DirectoryResult
from ..abstractions.contracts import ResponseBase
from ..abstractions.handler import CmdHandlerBase


class PMatchResponse(ResponseBase):
    _result: DirectoryResult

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

    def build(self) -> None:
        result = self._result
        if result.hidden:
            self.sending_buffer = "\\profilelist\\\\hidden\\1\\final\\"
            return
        ids = "".join(f"\\o\\{i}" for i in result.buddies)
        self.sending_buffer = (
            f"\\profilelist\\\\count\\{len(result.buddies)}{ids}\\pldone\\final\\"
        )


class PMatchHandler(CmdHandlerBase):
    _result: DirectoryResult
    _response: PMatchResponse


class ProfileListHandler(CmdHandlerBase):
    _result: DirectoryResult
    _response: ProfileListResponse
