from core.configs import CONFIG
from frontends.library.abstractions.handler import CmdHandlerBase as BaseHandler


class CmdHandlerBase(BaseHandler):
    def _prepare_data(self):
        from frontends.verification.accounts import prepare

        super()._prepare_data()
        prepare(self._temp_data["info"], self._temp_data["data"], self._request)

    def _get_url(self) -> str:
        return f"{CONFIG.frontend.backend.http_url}/GameSpy/{self._client.server_config.server_name}/{type(self).__name__}"
