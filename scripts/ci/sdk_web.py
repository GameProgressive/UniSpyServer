"""Give the pinned SAKE probe a live GP ticket, leaving the SDK untouched."""

from pathlib import Path
import sys

source = Path(sys.argv[1]).read_text()
fixture = 'sakeSetProfile(s, 3, "test");'
if source.count(fixture) != 1:
    raise SystemExit("Recheck the pinned SDK's SAKE login fixture")
# Only the temporary test client changes. It must stay connected until the
# SAKE callback returns, since GP logout invalidates its ticket.
source = source.replace(
    "static int done, reject;",
    """
#include "GP/gp.h"
extern char GPConnectionManagerHostname[];
static int done, reject;
static void profile_cb(GPConnection *gp, void *arg, void *ctx) {
    GPConnectResponseArg *result = arg;
    if (result->result == GP_NO_ERROR)
        *(GPProfile *)ctx = result->profile;
}
""",
)
print(
    source.replace(
        fixture,
        """
    GPConnection gp;
    GPProfile profile = 0;
    char ticket[GP_LOGIN_TICKET_LEN] = {0};
    strcpy(GPConnectionManagerHostname, "127.0.0.1");
    if (gpInitialize(&gp, 0, 0, GP_PARTNERID_GAMESPY) != GP_NO_ERROR ||
        gpConnect(&gp, "sdkuser", "probe@example.com", "test1234", GP_FIREWALL,
                  GP_BLOCKING, profile_cb, &profile) != GP_NO_ERROR ||
        !profile || gpGetLoginTicket(&gp, ticket) != GP_NO_ERROR || !ticket[0])
        return 9;
    sakeSetProfile(s, profile, ticket);
""",
    )
)
