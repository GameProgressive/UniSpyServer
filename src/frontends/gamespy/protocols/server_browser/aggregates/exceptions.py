from core.contracts.server_browser.exceptions import (
    ServerBrowserException as ServerBrowserException,
)
from frontends.gamespy.library.exceptions.general import (
    get_exceptions_dict,
)

EXCEPTIONS = get_exceptions_dict(__name__)
