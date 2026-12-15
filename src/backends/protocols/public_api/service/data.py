from sqlalchemy import text
from sqlalchemy.orm import Session


def select_games(db: Session):
    return db.execute(
        text("""SELECT
        (SELECT count(*) FROM public_api.games),(SELECT max(updated_at) FROM public_api.catalog),
        (SELECT count(*) FROM public_api.servers),(SELECT max(update_time) FROM public_api.servers),
        (SELECT count(*) FROM gamespy.profiles WHERE status<>0),
        (SELECT count(*) FROM ea.fesl_sessions WHERE user_id IS NOT NULL AND expires_at>now()),
        (SELECT sum(played) FROM gamespy.atlas_statistics),
        (SELECT sum(event_id) FROM dwc.mkw_active)""")
    )
