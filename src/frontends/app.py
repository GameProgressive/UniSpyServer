import os
from pathlib import Path

from frontends.gamespy.library.extentions.debug_helper import DebugHelper

if __name__ == "__main__":
    DebugHelper.watch_if_requested(Path(__file__).resolve().parent)

    from core.contracts.gamespy.relay.settings import Player, load

    settings = load(Player)
    if settings.mode != "direct":
        import asyncio
        import logging

        from frontends.gamespy.protocols.relay.applications.player_launcher import main

        logging.basicConfig(level=logging.INFO)
        asyncio.run(main(settings))
        raise SystemExit(0)

    from core.configs import CONFIG
    from frontends.deployments.launcher import services as protocol_services
    from frontends.deployments.ssl_edge.server_launcher import Service as EdgeService
    from frontends.deployments.ssl_edge.server_launcher import enabled as edge_enabled
    from frontends.dwc.server_launcher import services as dwc_services
    from frontends.gamespy.protocols.chat.applications.server_launcher import (
        Service as chat,
    )
    from frontends.gamespy.protocols.game_status.applications.server_launcher import (
        Service as gs,
    )
    from frontends.gamespy.protocols.game_traffic_relay.applications.server_launcher import (
        Service as gtr,
    )
    from frontends.gamespy.protocols.gcdkey.applications.server_launcher import (
        Service as gcdkey,
    )
    from frontends.gamespy.protocols.natneg.applications.server_launcher import (
        Service as nn,
    )
    from frontends.gamespy.protocols.presence_connection_manager.applications.server_launcher import (
        Service as pcm,
    )
    from frontends.gamespy.protocols.presence_search_player.applications.server_launcher import (
        Service as psp,
    )
    from frontends.gamespy.protocols.query_report.applications.server_launcher import (
        Service as qr,
    )
    from frontends.gamespy.protocols.server_browser.applications.server_launcher import (
        ServiceV1 as sb1,
    )
    from frontends.gamespy.protocols.server_browser.applications.server_launcher import (
        ServiceV2 as sb2,
    )
    from frontends.gamespy.protocols.web_services.applications.server_launcher import (
        Service as web,
    )
    from frontends.library.abstractions.server_launcher import (
        ServiceBase,
        ServicesFactory,
    )

    launchers: list[ServiceBase] = [
        chat(),
        gs(),
        gtr(),
        nn(),
        pcm(),
        psp(),
        qr(),
        sb1(),
        sb2(),
        web(),
    ]
    if "GCDKey" in CONFIG.servers:
        launchers.append(gcdkey())

    launchers.extend(dwc_services())
    for group in ("ea", "sce", "publishers"):
        launchers.extend(protocol_services(group))

    if os.getenv("UNISPY_URS_ENABLED") == "1":
        from frontends.gamespy.protocols.urs.applications.server_launcher import (
            Service as UrsService,
        )

        launchers.append(UrsService())

    if edge_enabled():
        launchers.append(EdgeService())

    ServicesFactory(launchers).start()
