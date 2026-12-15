ROUTES: dict[str, str] = {}

DWC_NAS = "/DWC/NAS"

ROUTES.update(dict.fromkeys(["NAS"], DWC_NAS + "/PacketHandler"))

DWC_GAMESTATS2 = "/DWC/GameStats2"

ROUTES.update(dict.fromkeys(["GameStats2"], DWC_GAMESTATS2 + "/PacketHandler"))

DWC_DLS1 = "/DWC/DLS1"

ROUTES.update(dict.fromkeys(["DLS1"], DWC_DLS1 + "/PacketHandler"))

DWC_WAPP = "/DWC/WAPP"

ROUTES.update(dict.fromkeys(["WAPP"], DWC_WAPP + "/PacketHandler"))

DWC_WC24 = "/DWC/WiiConnect24"

ROUTES.update(dict.fromkeys(["WiiConnect24"], DWC_WC24 + "/PacketHandler"))

DWC_MKW = "/DWC/MKWRace"

ROUTES.update(dict.fromkeys(["MKWRace"], DWC_MKW + "/PacketHandler"))

DWC_GTS = "/DWC/PokemonGTS"

ROUTES.update(dict.fromkeys(["PokemonGTS"], DWC_GTS + "/PacketHandler"))

DWC_PLAZA = "/DWC/PokemonPlaza"

ROUTES.update(dict.fromkeys(["PokemonPlaza"], DWC_PLAZA + "/PacketHandler"))

DWC_VLDT = "/DWC/PokemonValidation"

ROUTES.update(dict.fromkeys(["PokemonValidation"], DWC_VLDT + "/PacketHandler"))

DWC_GAMESYNC = "/DWC/PokemonGameSync"

ROUTES.update(dict.fromkeys(["PokemonGameSync"], DWC_GAMESYNC + "/PacketHandler"))

DWC_TERMINAL = "/DWC/PokemonGlobalTerminal"

ROUTES.update(
    dict.fromkeys(
        ["PokemonGlobalTerminalGen4", "PokemonGlobalTerminalGen5"],
        DWC_TERMINAL + "/PacketHandler",
    )
)

EA_FESL = "/EA/FESL"

ROUTES.update(dict.fromkeys(["FESL", "FESLServer"], EA_FESL + "/FrameHandler"))

EA_THEATER = "/EA/Theater"

ROUTES.update(
    dict.fromkeys(
        ["Theater", "TheaterServer", "TheaterUDP", "TheaterServerUDP"],
        EA_THEATER + "/FrameHandler",
    )
)

EA_CNC = "/EA/CNCOnline"

ROUTES.update(dict.fromkeys(["CNCOnline", "CNCLadder"], EA_CNC + "/HttpHandler"))

EA_MANGLER = "/EA/CNCMangler"

ROUTES.update(dict.fromkeys(["CNCMangler"], EA_MANGLER + "/DatagramHandler"))

EA_CRYSIS2 = "/EA/Crysis2"

ROUTES.update(dict.fromkeys(["Crysis2"], EA_CRYSIS2 + "/HttpHandler"))

EA_BLAZE = "/EA/BlazeRedirector"

ROUTES.update(
    dict.fromkeys(["BlazeRedirector"], EA_BLAZE + "/GetServerInstanceHandler")
)

SCE_MUIS = "/SCE/MUIS"

ROUTES.update(dict.fromkeys(["MUIS", "MUISApi"], SCE_MUIS + "/FrameHandler"))

SCE_MAS = "/SCE/MAS"

ROUTES.update(dict.fromkeys(["MAS"], SCE_MAS + "/FrameHandler"))

SCE_MLS = "/SCE/MLS"

ROUTES.update(dict.fromkeys(["MLS"], SCE_MLS + "/FrameHandler"))

SCE_DME = "/SCE/DME"

ROUTES.update(dict.fromkeys(["DME", "DMEUDP", "DMENat"], SCE_DME + "/FrameHandler"))

SCE_DNAS = "/SCE/DNAS"

ROUTES.update(dict.fromkeys(["DNAS"], SCE_DNAS + "/HttpHandler"))

SCE_NP = "/SCE/NP"

ROUTES.update(dict.fromkeys(["NP", "NPUDP"], SCE_NP + "/FrameHandler"))

SCE_SVO = "/SCE/SVO"

ROUTES.update(dict.fromkeys(["SVO", "SVOExtra"], SCE_SVO + "/HttpHandler"))

GAMESPY_PT = "/GameSpy/PT"

ROUTES.update(dict.fromkeys(["PT"], GAMESPY_PT + "/HttpHandler"))

GAMESPY_ARCADE = "/GameSpy/Arcade"

ROUTES.update(dict.fromkeys(["Arcade"], GAMESPY_ARCADE + "/HttpHandler"))

GAMESPY_BFMC = "/GameSpy/BFMC"

ROUTES.update(dict.fromkeys(["BFMC"], GAMESPY_BFMC + "/HttpHandler"))

GAMESPY_ACCOUNT_WEB = "/GameSpy/AccountWeb"

ROUTES.update(dict.fromkeys(["AccountWeb"], GAMESPY_ACCOUNT_WEB + "/HttpHandler"))

GAMESPY_BRIGADES = "/GameSpy/Brigades"

ROUTES.update(dict.fromkeys(["Brigades"], GAMESPY_BRIGADES + "/HttpHandler"))

GAMESPY_DIRECT2GAME = "/GameSpy/Direct2Game"

ROUTES.update(dict.fromkeys(["Direct2Game"], GAMESPY_DIRECT2GAME + "/HttpHandler"))

BIOWARE_NWMASTER = "/BioWare/NWMaster"

ROUTES.update(dict.fromkeys(["NWMaster"], BIOWARE_NWMASTER + "/DatagramHandler"))

ACTIVISION_TH = "/Activision/TonyHawk"

ROUTES.update(dict.fromkeys(["TonyHawk"], ACTIVISION_TH + "/HttpHandler"))

TEAM17_CONTENT = "/Team17/Team17"

ROUTES.update(dict.fromkeys(["Team17"], TEAM17_CONTENT + "/HttpHandler"))

PUBLIC_API_SERVICE = "/PublicAPI/Catalog"

ROUTES.update(dict.fromkeys(["PublicAPI"], PUBLIC_API_SERVICE + "/HttpHandler"))
