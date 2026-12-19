"""Run all protocol fixtures together on the isolated direct-mode CI host."""

from frontends.activision.protocols.tony_hawk.applications import (
    server_launcher as tony_hawk,
)
from frontends.app import gamespy_services
from frontends.bioware.protocols.neverwinter_nights_master.applications import (
    server_launcher as neverwinter_nights_master,
)
from frontends.electronic_arts.protocols.blaze_redirector.applications import (
    server_launcher as blaze_redirector,
)
from frontends.electronic_arts.protocols.command_and_conquer.applications import (
    server_launcher as command_and_conquer,
)
from frontends.electronic_arts.protocols.command_and_conquer_mangler.applications import (
    server_launcher as command_and_conquer_mangler,
)
from frontends.electronic_arts.protocols.crysis_2.applications import (
    server_launcher as crysis_2,
)
from frontends.electronic_arts.protocols.fesl.applications import (
    server_launcher as fesl,
)
from frontends.electronic_arts.protocols.theater.applications import (
    server_launcher as theater,
)
from frontends.gamespy.protocols.account_web.applications import (
    server_launcher as account_web,
)
from frontends.gamespy.protocols.arcade.applications import server_launcher as arcade
from frontends.gamespy.protocols.bfmc.applications import server_launcher as bfmc
from frontends.gamespy.protocols.brigades.applications import (
    server_launcher as brigades,
)
from frontends.gamespy.protocols.direct2game.applications import (
    server_launcher as direct2game,
)
from frontends.gamespy.protocols.patch_tracking.applications import (
    server_launcher as patch_tracking,
)
from frontends.gamespy.protocols.web_services.applications.client import (
    Client as WebClient,
)
from frontends.library.abstractions.server_launcher import ServiceBase, ServicesFactory
from frontends.library.network.http_handler import HttpsService
from frontends.nintendo_wifi_connection.protocols.dls1.applications import (
    server_launcher as dls1,
)
from frontends.nintendo_wifi_connection.protocols.game_stats_2.applications import (
    server_launcher as game_stats_2,
)
from frontends.nintendo_wifi_connection.protocols.mario_kart_wii.applications import (
    server_launcher as mario_kart_wii,
)
from frontends.nintendo_wifi_connection.protocols.nintendo_authentication_server.applications import (
    server_launcher as nintendo_authentication_server,
)
from frontends.nintendo_wifi_connection.protocols.pokemon_game_sync.applications import (
    server_launcher as pokemon_game_sync,
)
from frontends.nintendo_wifi_connection.protocols.pokemon_global_terminal.applications import (
    server_launcher as pokemon_global_terminal,
)
from frontends.nintendo_wifi_connection.protocols.pokemon_global_trade_station.applications import (
    server_launcher as pokemon_global_trade_station,
)
from frontends.nintendo_wifi_connection.protocols.pokemon_plaza.applications import (
    server_launcher as pokemon_plaza,
)
from frontends.nintendo_wifi_connection.protocols.pokemon_validation.applications import (
    server_launcher as pokemon_validation,
)
from frontends.nintendo_wifi_connection.protocols.wapp.applications import (
    server_launcher as wapp,
)
from frontends.nintendo_wifi_connection.protocols.wii_connect_24.applications import (
    server_launcher as wii_connect_24,
)
from frontends.public_api.protocols.service.applications import (
    server_launcher as service,
)
from frontends.relay.applications import server_launcher as unispy_relay_server
from frontends.sony_computer_entertainment.protocols.dme.applications import (
    server_launcher as dme,
)
from frontends.sony_computer_entertainment.protocols.dynamic_network_authentication_system.applications import (
    server_launcher as dynamic_network_authentication_system,
)
from frontends.sony_computer_entertainment.protocols.medius_authentication_server.applications import (
    server_launcher as medius_authentication_server,
)
from frontends.sony_computer_entertainment.protocols.medius_lobby_server.applications import (
    server_launcher as medius_lobby_server,
)
from frontends.sony_computer_entertainment.protocols.medius_universe_information_server.applications import (
    server_launcher as medius_universe_information_server,
)
from frontends.sony_computer_entertainment.protocols.np.applications import (
    server_launcher as np,
)
from frontends.sony_computer_entertainment.protocols.svo.applications import (
    server_launcher as svo,
)
from frontends.team17.protocols.content.applications import server_launcher as content

listeners = gamespy_services()
listeners.append(unispy_relay_server.Service())
listeners.append(
    ServiceBase(
        config_name="WebServicesHTTPS",
        client_cls=WebClient,
        network_server_cls=HttpsService,
    )
)
listeners.append(tony_hawk.Service())
listeners.append(neverwinter_nights_master.Service())
listeners.append(blaze_redirector.Service())
listeners.extend(command_and_conquer.services())
listeners.append(command_and_conquer_mangler.Service())
listeners.append(crysis_2.Service())
listeners.extend(fesl.services())
listeners.extend(theater.services())
listeners.append(account_web.Service())
listeners.append(arcade.Service())
listeners.append(bfmc.Service())
listeners.append(brigades.Service())
listeners.append(direct2game.Service())
listeners.append(patch_tracking.Service())
listeners.append(dls1.Service())
listeners.append(game_stats_2.Service())
listeners.append(mario_kart_wii.Service())
listeners.append(nintendo_authentication_server.Service())
listeners.append(pokemon_game_sync.Service())
listeners.extend(pokemon_global_terminal.services())
listeners.append(pokemon_global_trade_station.Service())
listeners.append(pokemon_plaza.Service())
listeners.append(pokemon_validation.Service())
listeners.append(wapp.Service())
listeners.append(wii_connect_24.Service())
listeners.append(service.Service())
listeners.extend(dme.services())
listeners.append(dynamic_network_authentication_system.Service())
listeners.append(medius_authentication_server.Service())
listeners.append(medius_lobby_server.Service())
listeners.extend(medius_universe_information_server.services())
listeners.extend(np.services())
listeners.extend(svo.services())
listeners.append(content.Service())
ServicesFactory(listeners).start()
