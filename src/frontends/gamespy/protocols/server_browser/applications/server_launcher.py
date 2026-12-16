from frontends.gamespy.library.abstractions.server_launcher import ServicesFactory
from frontends.gamespy.protocols.server_browser.v1.applications.server_launcher import (
    Service as ServiceV1,
)
from frontends.gamespy.protocols.server_browser.v2.applications.server_launcher import (
    Service as ServiceV2,
)

__all__ = ["ServiceV1", "ServiceV2"]
if __name__ == "__main__":
    from frontends.gamespy.library.extentions.debug_helper import DebugHelper

    sb2 = ServiceV2()
    sb1 = ServiceV1()
    helper = DebugHelper("./frontends/", ServicesFactory([sb1, sb2]))
    helper.start()
