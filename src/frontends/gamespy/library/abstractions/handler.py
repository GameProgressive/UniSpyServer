from core.configs import CONFIG
from frontends.library.abstractions.handler import CmdHandlerBase as BaseHandler


class CmdHandlerBase(BaseHandler):
    def _get_url(self) -> str:
        return f"{CONFIG.frontend.backend.http_url}/GameSpy/{self._client.server_config.server_name}/{type(self).__name__}"
