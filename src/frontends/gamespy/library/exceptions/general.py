"""Compatibility imports for shared frontend primitives."""

from frontends.library.exceptions.general import (
    DatabaseConnectionException as DatabaseConnectionException,
)
from frontends.library.exceptions.general import (
    RedisConnectionException as RedisConnectionException,
)
from frontends.library.exceptions.general import UniSpyException as UniSpyException
from frontends.library.exceptions.general import (
    UniSpyExceptionValidator as UniSpyExceptionValidator,
)
from frontends.library.exceptions.general import (
    get_exceptions_dict as get_exceptions_dict,
)
from frontends.library.exceptions.general import handle_exception as handle_exception
