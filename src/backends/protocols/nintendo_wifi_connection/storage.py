import sqlalchemy as sa
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from core.settings import runtime_options


def check_storage() -> None:
    """Fail at startup if the operator enabled DWC on an old database."""
    if not runtime_options.get("UNISPY_DWC_SERVICES"):
        return
    with Session(get_engine()) as conn:
        installed = conn.scalar(
            sa.select(
                sa.and_(
                    sa.func.to_regclass(sa.literal("dwc.nas_accounts")).is_not(None),
                    sa.func.to_regclass(sa.literal("dwc.pkmn_terminal_gallery")).is_not(
                        None
                    ),
                )
            )
        )
        if not installed:
            raise RuntimeError("Initialize a fresh database with common/init.sql before enabling DWC")
