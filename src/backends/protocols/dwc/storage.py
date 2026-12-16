from core.settings import runtime_options

from sqlalchemy import text

from backends.library.database.engine import get_engine
from core.contracts.dwc.services import rpc_token


def check_storage() -> None:
    """Fail at startup if the operator enabled DWC on an old database."""
    if not runtime_options.get("UNISPY_DWC_RPC_TOKEN"):
        return
    rpc_token()
    with get_engine().connect() as conn:
        installed = conn.scalar(
            text(
                "SELECT to_regclass('dwc.nas_accounts') IS NOT NULL "
                "AND to_regclass('dwc.pkmn_terminal_gallery') IS NOT NULL"
            )
        )
        if not installed:
            raise RuntimeError("Apply common/migrations/dwc.sql before enabling DWC")
