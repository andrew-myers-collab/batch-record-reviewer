"""Signature and user checks BRR020 to BRR026.

The tool reads the signature rows only. It does not create or verify
electronic signatures and does not check passwords or identity.
"""
from .model import Finding


def check(ctx):
    out = []
    steps = ctx.template.steps
    by_step = {}
    for s in ctx.signatures:
        by_step.setdefault(s.step_id, []).append(s)

    for step in steps.values():
        sigs = by_step.get(step.step_id, [])
        performed = [s for s in sigs if s.meaning == "performed"]
        verified = [s for s in sigs if s.meaning == "verified"]
        if ctx.step_rows(step.step_id) and not performed:
            out.append(Finding("BRR020", step.step_id, message="step has rows but no performed signature"))
        if step.verified and not verified:
            out.append(Finding("BRR021", step.step_id, message=(
                f"no verified signature; template asks for {' or '.join(step.verified)}")))
        both = sorted({s.user_id for s in performed} & {s.user_id for s in verified})
        if both:
            out.append(Finding("BRR022", step.step_id, message=(
                f"{', '.join(both)} signed both performed and verified")))

    # BRR023: signature before the last original entry of its step.
    for s in ctx.signatures:
        rows = ctx.step_rows(s.step_id, original_only=True, timed_only=True)
        if s.t and rows:
            last = max(rows, key=lambda r: r.t)
            if s.t < last.t:
                out.append(Finding("BRR023", s.step_id, message=(
                    f"{s.meaning} signature by {s.user_id} at {s.signed_at} is before the last entry "
                    f"{last.row_id} at {last.recorded_at}")))

    # BRR024: correction after the last verified signature of its step.
    for r in ctx.rows:
        if not (r.correction_of and r.t):
            continue
        times = [s.t for s in by_step.get(r.step_id, []) if s.meaning == "verified" and s.t]
        if times and r.t > max(times):
            out.append(Finding("BRR024", r.step_id, r.entry_id, r.row_id, (
                f"correction at {r.recorded_at} is after the verified signature; "
                "the signature may not cover it")))

    # BRR025: signer unknown, wrong role, or not active.
    for s in ctx.signatures:
        step = steps.get(s.step_id)
        roles = []
        if step and s.meaning in ("performed", "verified"):
            roles = step.performed if s.meaning == "performed" else step.verified
        user = ctx.users.get(s.user_id)
        why = None
        if user is None:
            why = "is not in users.csv"
        elif not set(user.roles) & set(roles):
            why = f"has no template role for '{s.meaning}' ({' or '.join(roles) or 'none'})"
        elif s.t and not user.active_at(s.t):
            why = f"is not active at {s.signed_at}"
        if why:
            out.append(Finding("BRR025", s.step_id, message=f"{s.meaning} signer {s.user_id} {why}"))

    # BRR026: entry user unknown or not active.
    for r in ctx.rows:
        user = ctx.users.get(r.user_id)
        why = None
        if user is None:
            why = "is not in users.csv"
        elif r.t and not user.active_at(r.t):
            why = f"is not active at {r.recorded_at}"
        if why:
            out.append(Finding("BRR026", r.step_id, r.entry_id, r.row_id, f"user {r.user_id} {why}"))
    return out
