# Frontend protocol contracts

Apply these rules to every new or modified frontend protocol command under
`src/frontends/` and its shared contracts in `src/core/contracts/`. This includes
ports from other languages. Follow the GameSpy `presence_search_player` pattern
even when neighboring code still uses a different design.

## Read before editing

Trace the Check command through these files. Use Nicks for collection results.
Paths are relative to the repository root.

- [Shared requests](src/core/contracts/presence_search_player/requests.py)
- [Shared results](src/core/contracts/presence_search_player/results.py)
- [Protocol bases](src/frontends/gamespy/protocols/presence_search_player/abstractions/contracts.py)
- [Requests](src/frontends/gamespy/protocols/presence_search_player/contracts/requests.py)
- [Results](src/frontends/gamespy/protocols/presence_search_player/contracts/results.py)
- [Responses](src/frontends/gamespy/protocols/presence_search_player/contracts/responses.py)
- [Switcher](src/frontends/gamespy/protocols/presence_search_player/applications/switcher.py)
- [Handlers](src/frontends/gamespy/protocols/presence_search_player/applications/handlers.py)

## Request

- Define typed fields in the shared request contract. Import the protocol's
  shared requests module as `fnt` in frontend `contracts/requests.py`.
- Declare each concrete command as `class XxxRequest(fnt.XxxRequest, RequestBase)`.
  Use the local protocol base. Keep common decoding in that base or shared helpers.
- Implement an explicit `@staticmethod` named `gs_parse` on every concrete request.
  Annotate `raw_request` with the actual protocol input type and return
  `"XxxRequest"`. Follow this sequence from CheckRequest.

  ```python
  class XxxRequest(fnt.XxxRequest, RequestBase):
      @staticmethod
      def gs_parse(raw_request: str) -> "XxxRequest":
          data = RequestBase.gs_parse(raw_request)
          data_dict = data.model_dump()
          # Map command-specific fields here.
          data = XxxRequest(**data_dict)
          return data
  ```

- Preserve the protocol's keys, defaults, validation and encoding. Decode each
  layer once. Avoid model wrappers, generic classmethod factories and inheritance
  from another protocol's concrete request.

## Result

- Define `XxxResult(ResultBase)` once in shared `contracts/<protocol>/results.py`
  under `src/core/`. Use typed fields and explicit Pydantic models for nested
  records, as in `NickResultData` and `NicksResult`.
- In frontend `contracts/results.py`, explicitly re-export the shared classes
  with same-name aliases, including nested record types. Follow this example.

  ```python
  from core.contracts.presence_search_player.results import CheckResult as CheckResult
  ```

- Keep the same class identity across frontend and backend. Do not duplicate,
  subclass or wrap results in the frontend. Keep wire formatting in Response.

## Response

- In frontend `contracts/responses.py`, follow `CheckResponse` for each reply.
  Import the result from local `.results`. Use this class structure.

  ```python
  class XxxResponse(ResponseBase):
      _result: XxxResult

      def __init__(self, result: XxxResult) -> None:
          assert isinstance(result, XxxResult)
          super().__init__(result)

      def build(self):
          self.sending_buffer = ...  # Replace with the encoded reply.
  ```

- Build the reply from typed `self._result` fields. Set `self.sending_buffer`
  on every reply path. Preserve the actual protocol's buffer type, field order,
  framing, error responses and empty results. Keep transport sends and business
  logic outside `build()`. Preserve one-way commands without inventing replies.

## Integration and verification

- Dispatch through `XxxRequest.gs_parse(raw_request)` in the switcher. Follow
  `CheckHandler` for concrete class annotations on `_request`, `_result` and
  `_response` for request/reply commands. Read typed request fields directly.
  Keep wire-field extraction out of handlers.
- When migrating a wrapper, update its consumers together. Preserve genuine
  contract fields named `data`, such as `NicksResult.data`.
- Add or update tests for concrete parsed types and mapped values, shared result
  identity, dispatch and exact encoded replies. Cover relevant error and empty
  cases. Run affected tests and type checks. Report any checks that could not run.
