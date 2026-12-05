"""Sequence and time window checks BRR010, BRR011, BRR012.

BRR010 and BRR012 use original rows only, so a later correction does not
make a step look late or long. Rows without a valid time take no part.
"""
from .model import Finding


def check(ctx):
    out = []
    steps = ctx.template.steps
    timed = {sid: ctx.step_rows(sid, original_only=True, timed_only=True) for sid in steps}

    # BRR010: compare each step with the previous seq group (steps with equal seq run in parallel).
    seqs = sorted({s.seq for s in steps.values()})
    for step in steps.values():
        rows = timed[step.step_id]
        lower = [q for q in seqs if q < step.seq]
        if not rows or not lower:
            continue
        prev = lower[-1]
        prev_rows = [r for s in steps.values() if s.seq == prev for r in timed[s.step_id]]
        if not prev_rows:
            continue
        first = min(rows, key=lambda r: r.t)
        last_prev = max(prev_rows, key=lambda r: r.t)
        if first.t < last_prev.t:
            out.append(Finding("BRR010", step.step_id, message=(
                f"first entry {first.recorded_at} ({first.row_id}) is before the last entry of seq "
                f"{prev}: {last_prev.recorded_at} ({last_prev.step_id} {last_prev.row_id})")))

    # BRR011: entry or signature time outside the batch window.
    b = ctx.batch

    def outside(t):
        if b.start_t and t < b.start_t:
            return f"before batch start {b.started_at}"
        if b.close_t and t > b.close_t:
            return f"after batch close {b.closed_at}"
        return None

    for r in ctx.rows:
        why = r.t and outside(r.t)
        if why:
            out.append(Finding("BRR011", r.step_id, r.entry_id, r.row_id,
                               f"recorded_at {r.recorded_at} is {why}"))
    for s in ctx.signatures:
        why = s.t and outside(s.t)
        if why:
            out.append(Finding("BRR011", s.step_id, message=(
                f"{s.meaning} signature by {s.user_id} at {s.signed_at} is {why}")))

    # BRR012: step duration above max_minutes.
    for step in steps.values():
        rows = timed[step.step_id]
        if step.max_minutes is None or len(rows) < 2:
            continue
        minutes = (max(r.t for r in rows) - min(r.t for r in rows)).total_seconds() / 60
        if minutes > step.max_minutes:
            out.append(Finding("BRR012", step.step_id, message=(
                f"step took {minutes:g} min, above max {step.max_minutes:g} min")))
    return out
