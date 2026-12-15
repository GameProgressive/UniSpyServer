"""Compatibility imports for shared frontend primitives."""

from frontends.library.abstractions.connections import ConnectionBase as ConnectionBase
from frontends.library.abstractions.connections import (
    HttpConnectionBase as HttpConnectionBase,
)
from frontends.library.abstractions.connections import (
    NetworkServiceBase as NetworkServiceBase,
)
from frontends.library.abstractions.connections import ServerParams as ServerParams
from frontends.library.abstractions.connections import (
    TcpConnectionBase as TcpConnectionBase,
)
from frontends.library.abstractions.connections import (
    UdpConnectionBase as UcpConnectionBase,
)
from frontends.library.abstractions.connections import WorkerMixin as WorkerMixin
