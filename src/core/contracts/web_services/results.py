import core.contracts.base as core


class SubmissionResult(core.ResultBase):
    action: str
    competition: bool
    body: dict[str, object]
