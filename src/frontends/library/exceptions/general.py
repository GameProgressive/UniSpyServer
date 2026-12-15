from typing import TYPE_CHECKING

from core.configs import CONFIG
from core.exceptions.general import (
    DatabaseConnectionException as DatabaseConnectionException,
)
from core.exceptions.general import RedisConnectionException as RedisConnectionException
from core.exceptions.general import UniSpyException as UniSpyException
from core.exceptions.general import UniSpyExceptionValidator as UniSpyExceptionValidator
from core.exceptions.general import get_exceptions_dict as get_exceptions_dict
from core.log_manager import GLOBAL_LOGGER
from frontends.library.abstractions.contracts import ResponseBase

if TYPE_CHECKING:
    from frontends.library.abstractions.client import ClientBase


def handle_exception(e: Exception, client: "ClientBase | None" = None) -> None:
    # Validation exceptions can include the entire raw packet and session tokens.
    if client is None:
        GLOBAL_LOGGER.error(type(e).__name__)
    elif isinstance(e, UniSpyException):
        client.log_error(e.message)
        if isinstance(e, ResponseBase):
            client.send(e)
    elif isinstance(e, BrokenPipeError):
        client.log_warn("Client disconnected")
    else:
        client.log_error(f"Failed to handle packet ({type(e).__name__})")
    if CONFIG.unittest.is_raise_except:
        raise e
