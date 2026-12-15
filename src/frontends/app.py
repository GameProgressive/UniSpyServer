from pathlib import Path

from frontends.gamespy.library.extentions.debug_helper import DebugHelper

if __name__ == "__main__":
    DebugHelper.watch_if_requested(Path(__file__).resolve().parent)

    from core.relay.settings import Player, load

    settings = load(Player)
    if settings.mode != "direct":
        import asyncio
        import logging
        from frontends.relay.client import main

        logging.basicConfig(level=logging.INFO)
        asyncio.run(main(settings))
        raise SystemExit(0)

    from frontends.gamespy.library.abstractions.server_launcher import ServicesFactory
    from frontends.gamespy.protocols.chat.applications.server_launcher import (
        Service as chat,
    )
    from frontends.gamespy.protocols.game_status.applications.server_launcher import (
        Service as gs,
    )
    from frontends.gamespy.protocols.game_traffic_relay.applications.server_launcher import (
        Service as gtr,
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
        ServiceV2 as sb2,
    )
    from frontends.gamespy.protocols.web_services.applications.server_launcher import (
        Service as web,
    )

    launchers = [chat(), gs(), gtr(), nn(), pcm(), psp(), qr(), sb1(), sb2(), web()]

    ServicesFactory(launchers).start()

