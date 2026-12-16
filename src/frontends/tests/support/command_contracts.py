"""Expected operation contracts, independent of the installed switchers."""

from core.contracts.ea import fesl_commands, theater_commands
from core.contracts.routes import (
    EA_FESL,
    EA_THEATER,
    SCE_DME,
    SCE_MAS,
    SCE_MLS,
    SCE_MUIS,
    SCE_NP,
)
from core.contracts.sce import (
    dme_commands,
    mas_commands,
    mls_commands,
    muis_commands,
    np_commands,
)

SERVICES = {
    "mas": (SCE_MAS, mas_commands),
    "muis": (SCE_MUIS, muis_commands),
    "mls": (SCE_MLS, mls_commands),
    "dme": (SCE_DME, dme_commands),
    "np": (SCE_NP, np_commands),
    "fesl": (EA_FESL, fesl_commands),
    "theater": (EA_THEATER, theater_commands),
}
