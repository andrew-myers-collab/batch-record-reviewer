"""Time parse (ISO 8601 with UTC offset) and the BRR013 check."""
from datetime import datetime, timedelta, timezone

from .model import Finding


def parse(text):
    """Return (UTC datetime, None) or (None, reason)."""
    try:
        dt = datetime.fromisoformat(text.strip())
    except ValueError:
        return None, "is not ISO 8601"
    if dt.tzinfo is None:
        return None, "has no UTC offset"
    return dt.astimezone(timezone.utc), None


def to_utc(text):
    return parse(text)[0]


def parse_active(text, end=False):
    """Parse a users.csv active date. A plain date covers the full UTC day."""
    text = text.strip()
    if not text:
        return None
    if len(text) == 10:  # YYYY-MM-DD
        day = datetime.fromisoformat(text).replace(tzinfo=timezone.utc)
        return day + timedelta(days=1) if end else day
    dt, reason = parse(text)
    if dt is None:
        raise ValueError(f"active date '{text}' {reason}")
    return dt


def check(ctx):
    out = []
    b = ctx.batch
    for name, text in (("started_at", b.started_at), ("closed_at", b.closed_at)):
        reason = parse(text)[1]
        if reason:
            out.append(Finding("BRR013", message=f"batch {name} '{text}' {reason}"))
    for r in ctx.rows:
        reason = parse(r.recorded_at)[1]
        if reason:
            out.append(Finding("BRR013", r.step_id, r.entry_id, r.row_id,
                               f"recorded_at '{r.recorded_at}' {reason}"))
    for s in ctx.signatures:
        reason = parse(s.signed_at)[1]
        if reason:
            out.append(Finding("BRR013", s.step_id, message=f"{s.meaning} signature by {s.user_id}: "
                                                            f"signed_at '{s.signed_at}' {reason}"))
    return out
