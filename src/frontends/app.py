from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from frontends.library.extentions.debug_helper import DebugHelper

if TYPE_CHECKING:
    from frontends.library.abstractions.server_launcher import ServiceBase


def gamespy_services() -> list[ServiceBase]:
    from core.configs import CONFIG
    from frontends.gamespy.protocols.cdkey.applications.server_launcher import (
        Service as cdkey,
    )
    from frontends.gamespy.protocols.chat.applications.server_launcher import (
        Service as chat,
    )
    from frontends.gamespy.protocols.game_status.applications.server_launcher import (
        Service as gs,
    )
    from frontends.gamespy.protocols.nat_negotiation.applications.server_launcher import (
        services as negotiation_services,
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

    launchers: list[ServiceBase] = [
        chat(),
        gs(),
        *negotiation_services(),
        pcm(),
        psp(),
        qr(),
        sb1(),
        sb2(),
        web(),
    ]
    if "CDKey" in CONFIG.servers:
        launchers.append(cdkey())

    return launchers


if __name__ == "__main__":
    DebugHelper.watch_if_requested(Path(__file__).resolve().parent)

    from frontends.gamespy.protocols.quic_relay.settings import Player, load

    settings = load(Player)
    if settings.mode != "direct":
        import asyncio
        import logging

        from frontends.gamespy.protocols.quic_relay.applications.player_launcher import (
            main,
        )

        logging.basicConfig(level=logging.INFO)
        asyncio.run(main(settings))
        raise SystemExit(0)

    from frontends.library.abstractions.server_launcher import ServicesFactory

    ServicesFactory(gamespy_services()).start()
