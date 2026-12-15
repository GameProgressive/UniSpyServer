"""Offline Statsmaster operations, run with python -m ...game_status.manage."""

import argparse

from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.statsmaster import StatsProcessor

from .statsmaster import rebuild, render


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game")
    parser.add_argument(
        "action",
        choices=(
            "publish",
            "pause",
            "resume",
            "rebuild",
            "preview",
            "exclude",
            "restore",
        ),
    )
    parser.add_argument(
        "--package", choices=("st_highscore", "st_rank", "thug", "thug2")
    )
    parser.add_argument("--report", type=int)
    parser.add_argument("--page")
    parser.add_argument("--pid", default="")
    args = parser.parse_args()
    game = args.game.lower()
    with Session(get_engine()) as db, db.begin():
        cfg = db.get(StatsProcessor, game, with_for_update=True)
        if args.action == "publish":
            if not args.package:
                parser.error("publish requires --package")
            if cfg is None:
                db.add(
                    StatsProcessor(game_name=game, package=args.package, enabled=False)
                )
            else:
                cfg.package = args.package
                cfg.enabled = False
            print("Processor paused. Run resume to process retained reports.")
            return
        if not cfg:
            parser.error("unknown game processor")
        if args.action == "pause":
            cfg.enabled = False
            return
        if args.action in ("exclude", "restore") and not args.report:
            parser.error("select a report with --report")
        if args.action in ("resume", "preview"):
            cfg.enabled = True
        options = (
            {args.action: args.report} if args.action in ("exclude", "restore") else {}
        )
        print("Processed", rebuild(db, game, **options))
        if args.action == "preview":
            if args.page:
                print(render(db, game, args.page, args.pid))
            db.rollback()


if __name__ == "__main__":
    main()
