from typing import NamedTuple

import core.contracts.gamespy.relay.wire as wire


class Route(NamedTuple):
    role: wire.Role
    peer: wire.Role

    @classmethod
    def paired(cls, role: wire.Role):
        return cls(role, (role[0], 1 - role[1]))
