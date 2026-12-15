from sqlalchemy import text
from sqlalchemy.orm import Session


def select_account_web_pages(db: Session, params):
    return db.scalar(
        text("SELECT body FROM gamespy.account_web_pages WHERE path=:path"), params
    )


def delete_account_web_limits(db: Session):
    return db.execute(
        text(
            "DELETE FROM gamespy.account_web_limits WHERE window_start<now()-interval '1 minute'"
        )
    )


def insert_account_web_limits(db: Session, params):
    return db.scalar(
        text("""INSERT INTO gamespy.account_web_limits AS l(client) VALUES(:ip)
        ON CONFLICT(client) DO UPDATE SET
            requests=CASE WHEN l.window_start<=excluded.window_start-interval '1 second'
                          THEN 1 ELSE l.requests+1 END,
            window_start=CASE WHEN l.window_start<=excluded.window_start-interval '1 second'
                              THEN excluded.window_start ELSE l.window_start END
        RETURNING requests"""),
        params,
    )


def select_users(db: Session, params):
    return db.scalar(
        text("""SELECT id FROM gamespy.users
              WHERE email=:email AND NOT deleted AND NOT banned AND password<>''"""),
        params,
    )


def with_account_web_reminders(db: Session, params):
    return db.scalar(
        text("""WITH claimed AS (
            INSERT INTO gamespy.account_web_reminders AS r(user_id,next_allowed_at)
            VALUES(:user,clock_timestamp()+make_interval(secs=>:seconds))
            ON CONFLICT(user_id) DO UPDATE SET next_allowed_at=excluded.next_allowed_at
            WHERE r.next_allowed_at<=clock_timestamp() RETURNING user_id
        ) INSERT INTO gamespy.account_web_queue(user_id) SELECT user_id FROM claimed RETURNING request_id"""),
        params,
    )
