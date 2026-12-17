import sqlalchemy as sa
from sqlalchemy.orm import Session

from backends.library.database.atlas import AtlasStatistic
from backends.library.database.gamespy import Profiles
from backends.library.database.protocols.nintendo_wifi_connection import DwcMkwActive
from backends.library.database.protocols.electronic_arts import EaFeslSessions
from backends.library.database.protocols.public_api import (
    PublicApiCatalog,
    PublicApiGames,
    PublicApiServers,
)


def select_games(db: Session):
    return db.execute(
        sa.select(
            sa.select(sa.func.count()).select_from(PublicApiGames).scalar_subquery(),
            sa.select(sa.func.max(PublicApiCatalog.updated_at))
            .select_from(PublicApiCatalog)
            .scalar_subquery(),
            sa.select(sa.func.count()).select_from(PublicApiServers).scalar_subquery(),
            sa.select(sa.func.max(PublicApiServers.update_time))
            .select_from(PublicApiServers)
            .scalar_subquery(),
            sa.select(sa.func.count())
            .select_from(Profiles)
            .where(Profiles.status != sa.literal(0))
            .scalar_subquery(),
            sa.select(sa.func.count())
            .select_from(EaFeslSessions)
            .where(
                sa.and_(
                    EaFeslSessions.user_id.is_not(None),
                    (EaFeslSessions.expires_at > sa.func.now()),
                )
            )
            .scalar_subquery(),
            sa.select(sa.func.sum(AtlasStatistic.played))
            .select_from(AtlasStatistic)
            .scalar_subquery(),
            sa.select(sa.func.sum(DwcMkwActive.event_id))
            .select_from(DwcMkwActive)
            .scalar_subquery(),
        )
    )
