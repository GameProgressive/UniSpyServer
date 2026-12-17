"""Explicit listener classes. Server names never determine import paths."""

from frontends.activision.protocols.tony_hawk.applications.server_launcher import (
    Service as TonyHawkServiceType,
)
from frontends.bioware.protocols.neverwinter_nights_master.applications.server_launcher import (
    Service as NWMasterServiceType,
)
from frontends.electronic_arts.protocols.blaze_redirector.applications.server_launcher import (
    Service as BlazeRedirectorServiceType,
)
from frontends.electronic_arts.protocols.command_and_conquer.applications.server_launcher import (
    CNCLadderService as CNCLadderServiceType,
)
from frontends.electronic_arts.protocols.command_and_conquer.applications.server_launcher import (
    Service as CNCOnlineServiceType,
)
from frontends.electronic_arts.protocols.crysis_2.applications.server_launcher import (
    Service as Crysis2ServiceType,
)
from frontends.electronic_arts.protocols.fesl.applications.server_launcher import (
    FESLServerService as FESLServerServiceType,
)
from frontends.electronic_arts.protocols.fesl.applications.server_launcher import (
    Service as FESLServiceType,
)
from frontends.electronic_arts.protocols.command_and_conquer_mangler.applications.server_launcher import (
    Service as CNCManglerServiceType,
)
from frontends.electronic_arts.protocols.theater.applications.server_launcher import (
    Service as TheaterServiceType,
)
from frontends.electronic_arts.protocols.theater.applications.server_launcher import (
    TheaterServerService as TheaterServerServiceType,
)
from frontends.electronic_arts.protocols.theater.applications.server_launcher import (
    TheaterServerUDPService as TheaterServerUDPServiceType,
)
from frontends.electronic_arts.protocols.theater.applications.server_launcher import (
    TheaterUDPService as TheaterUDPServiceType,
)
from frontends.gamespy.protocols.account_web.applications.server_launcher import (
    Service as AccountWebServiceType,
)
from frontends.gamespy.protocols.arcade.applications.server_launcher import (
    Service as ArcadeServiceType,
)
from frontends.gamespy.protocols.bfmc.applications.server_launcher import (
    Service as BFMCServiceType,
)
from frontends.gamespy.protocols.brigades.applications.server_launcher import (
    Service as BrigadesServiceType,
)
from frontends.gamespy.protocols.direct2game.applications.server_launcher import (
    Service as Direct2GameServiceType,
)
from frontends.gamespy.protocols.patch_tracking.applications.server_launcher import (
    Service as PTServiceType,
)
from frontends.public_api.protocols.service.applications.server_launcher import (
    Service as PublicAPIServiceType,
)
from frontends.sony_computer_entertainment.protocols.dme.applications.server_launcher import (
    DMENatService as DMENatServiceType,
)
from frontends.sony_computer_entertainment.protocols.dme.applications.server_launcher import (
    DMEUDPService as DMEUDPServiceType,
)
from frontends.sony_computer_entertainment.protocols.dme.applications.server_launcher import (
    Service as DMEServiceType,
)
from frontends.sony_computer_entertainment.protocols.dynamic_network_authentication_system.applications.server_launcher import (
    Service as DNASServiceType,
)
from frontends.sony_computer_entertainment.protocols.medius_authentication_server.applications.server_launcher import (
    Service as MASServiceType,
)
from frontends.sony_computer_entertainment.protocols.medius_lobby_server.applications.server_launcher import (
    Service as MLSServiceType,
)
from frontends.sony_computer_entertainment.protocols.medius_universe_information_server.applications.server_launcher import (
    MUISApiService as MUISApiServiceType,
)
from frontends.sony_computer_entertainment.protocols.medius_universe_information_server.applications.server_launcher import (
    Service as MUISServiceType,
)
from frontends.sony_computer_entertainment.protocols.np.applications.server_launcher import (
    NPUDPService as NPUDPServiceType,
)
from frontends.sony_computer_entertainment.protocols.np.applications.server_launcher import (
    Service as NPServiceType,
)
from frontends.sony_computer_entertainment.protocols.svo.applications.server_launcher import (
    Service as SVOServiceType,
)
from frontends.sony_computer_entertainment.protocols.svo.applications.server_launcher import (
    SVOExtraService as SVOExtraServiceType,
)
from frontends.team17.protocols.content.applications.server_launcher import (
    Service as Team17ServiceType,
)

SERVICES = {
    "FESL": FESLServiceType,
    "FESLServer": FESLServerServiceType,
    "Theater": TheaterServiceType,
    "TheaterServer": TheaterServerServiceType,
    "TheaterUDP": TheaterUDPServiceType,
    "TheaterServerUDP": TheaterServerUDPServiceType,
    "CNCOnline": CNCOnlineServiceType,
    "CNCLadder": CNCLadderServiceType,
    "CNCMangler": CNCManglerServiceType,
    "Crysis2": Crysis2ServiceType,
    "BlazeRedirector": BlazeRedirectorServiceType,
    "MUIS": MUISServiceType,
    "MUISApi": MUISApiServiceType,
    "MAS": MASServiceType,
    "MLS": MLSServiceType,
    "DME": DMEServiceType,
    "DMEUDP": DMEUDPServiceType,
    "DMENat": DMENatServiceType,
    "DNAS": DNASServiceType,
    "NP": NPServiceType,
    "NPUDP": NPUDPServiceType,
    "SVO": SVOServiceType,
    "SVOExtra": SVOExtraServiceType,
    "PT": PTServiceType,
    "Arcade": ArcadeServiceType,
    "BFMC": BFMCServiceType,
    "AccountWeb": AccountWebServiceType,
    "Brigades": BrigadesServiceType,
    "Direct2Game": Direct2GameServiceType,
    "NWMaster": NWMasterServiceType,
    "TonyHawk": TonyHawkServiceType,
    "Team17": Team17ServiceType,
    "PublicAPI": PublicAPIServiceType,
}


def service_type(name):
    return SERVICES[name]
