import traceback
from typing import TYPE_CHECKING, Optional, cast

from core.exceptions.general import (
    DatabaseConnectionException as DatabaseConnectionException,
)
from core.exceptions.general import RedisConnectionException as RedisConnectionException
from core.exceptions.general import UniSpyException as UniSpyException
from core.exceptions.general import UniSpyExceptionValidator as UniSpyExceptionValidator
from core.exceptions.general import get_exceptions_dict as get_exceptions_dict
from frontends.gamespy.library.abstractions.contracts import ResponseBase
from frontends.gamespy.library.configs import CONFIG
from frontends.gamespy.library.log.log_manager import GLOBAL_LOGGER

if TYPE_CHECKING:
    from frontends.gamespy.library.abstractions.client import ClientBase


def handle_exception(e: Exception, client: Optional["ClientBase"] = None):
    # first log the exception
    if client is None:
        GLOBAL_LOGGER.info(str(e))
    else:
        ex_type = type(e)
        # first we check if it is a ResponseBase
        if issubclass(ex_type, ResponseBase):
            assert isinstance(e, UniSpyException)
            ex: UniSpyException = e
            client.log_error(ex.message)
            exp_resp = e
            if TYPE_CHECKING:
                exp_resp = cast(ResponseBase, e)
            client.send(exp_resp)
        elif issubclass(ex_type, UniSpyException):
            assert isinstance(e, UniSpyException)
            ex: UniSpyException = e
            client.log_error(ex.message)
        elif issubclass(ex_type, BrokenPipeError):
            client.log_warn("client disconnect")

        else:
            client.log_error(traceback.format_exc())
    # if we are unittesting we raise the exception out
    if CONFIG.unittest.is_raise_except:
        raise e


if __name__ == "__main__":
    err = UniSpyException("test")
    pass
