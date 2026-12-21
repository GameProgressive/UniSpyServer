"""Read opaque resources and configured overrides."""

from sqlalchemy.orm import Session

from core.contracts.electronic_arts.crysis_2_results import Crysis2Result
from core.settings import runtime_options

from . import data as storage


def download(
    db: Session, name: str, alternative: str, allow_fallback: bool, use_overrides: bool
) -> Crysis2Result:
    if not name:
        return Crysis2Result(status=404)
    rows = storage.select_crysis2_webdata(
        db, {"name": name, "alternative": alternative}
    ).all()
    if len(rows) > 64:
        return Crysis2Result(status=503)
    items = {k: bytes(v) for k, v in rows if v is not None}
    if len(items) > 1 and not allow_fallback:
        return Crysis2Result(status=503)
    selected = name if name in items else alternative if alternative in items else ""
    config = (
        runtime_options.get("UNISPY_CRYSIS2_DATAPATCH_CVARS", "").strip()
        if not selected and use_overrides
        else ""
    )
    return Crysis2Result(
        resource=name, selected=selected, body=items.get(selected, b""), cvars=config
    )
