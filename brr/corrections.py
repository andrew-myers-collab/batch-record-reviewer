"""Correction chains, effective values, and checks BRR030, BRR031, BRR032, BRR050."""
from .model import Finding


def link_problem(row, all_rows):
    """Return why a correction link is bad, or None when it is good."""
    target = all_rows.get(row.correction_of)
    if target is None:
        return f"correction_of {row.correction_of} is an unknown row"
    if (target.batch_id, target.step_id, target.entry_id) != (row.batch_id, row.step_id, row.entry_id):
        return (f"correction_of {row.correction_of} is a row of another batch, step, or entry "
                f"({target.batch_id} {target.step_id}/{target.entry_id})")
    cur, seen = target, set()
    while cur is not None and cur.correction_of and cur.row_id not in seen:
        if cur.correction_of == row.row_id:
            return f"correction_of {row.correction_of} forms a loop back to {row.row_id}"
        seen.add(cur.row_id)
        cur = all_rows.get(cur.correction_of)
    return None


def analyze(ctx):
    """Return (findings, effective) where effective maps (step_id, entry_id) to a Row."""
    out, replaced, counts = [], set(), {}
    for r in ctx.rows:
        if not r.correction_of:
            if r.note:
                out.append(Finding("BRR050", r.step_id, r.entry_id, r.row_id, f"note: {r.note}"))
            continue
        counts[r.step_id] = counts.get(r.step_id, 0) + 1
        if not r.note:
            out.append(Finding("BRR030", r.step_id, r.entry_id, r.row_id,
                               f"correction of {r.correction_of} has no note (no reason given)"))
        problem = link_problem(r, ctx.all_rows)
        if problem:
            out.append(Finding("BRR032", r.step_id, r.entry_id, r.row_id, problem))
        else:
            replaced.add(r.correction_of)
    for step_id, n in counts.items():
        out.append(Finding("BRR031", step_id, message=f"{n} correction(s) in step"))
    # The effective value is the row that no good correction replaces; the last one wins.
    effective = {}
    for r in ctx.rows:
        if r.row_id not in replaced:
            effective[(r.step_id, r.entry_id)] = r
    return out, effective
