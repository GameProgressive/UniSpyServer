from typing import TYPE_CHECKING

from core.configs import CONFIG
from core.exceptions.general import (
    DatabaseConnectionException as DatabaseConnectionException,
)
from core.exceptions.general import UniSpyException as UniSpyException
from core.exceptions.general import UniSpyExceptionValidator as UniSpyExceptionValidator
from core.exceptions.general import get_exceptions_dict as get_exceptions_dict
from core.listener import format_event
from core.log_manager import GLOBAL_LOGGER

from ..abstractions.contracts import ResponseBase

if TYPE_CHECKING:
    from ..abstractions.client import ClientBase


def handle_exception(e: Exception, client: "ClientBase | None" = None) -> None:
    # Validation exceptions can include the entire raw packet and session tokens.
    if client is None:
        GLOBAL_LOGGER.error(format_event("error", type(e).__name__))
    elif isinstance(e, UniSpyException):
        client.log_error(e.message)
        if isinstance(e, ResponseBase):
            client.send(e)
    elif isinstance(e, BrokenPipeError):
        client.log_error(type(e).__name__, warning=True)
    else:
        client.log_error(f"Failed to handle packet ({type(e).__name__})")
    if CONFIG.unittest.is_raise_except:
        raise e
