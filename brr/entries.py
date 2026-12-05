"""Value and limit checks BRR001 to BRR007 on effective values."""
import math

from .model import Finding


def _outside(x, lo, hi):
    return (lo is not None and x < lo) or (hi is not None and x > hi)


def _range(lo, hi):
    return f"{'' if lo is None else lo}..{'' if hi is None else hi}"


def check(ctx, effective):
    out = []
    steps = ctx.template.steps
    for r in ctx.rows:
        if r.step_id not in steps:
            out.append(Finding("BRR007", r.step_id, r.entry_id, r.row_id,
                               f"step {r.step_id} is not in the template"))
        elif r.entry_id not in steps[r.step_id].entries:
            out.append(Finding("BRR007", r.step_id, r.entry_id, r.row_id,
                               f"entry {r.entry_id} is not in template step {r.step_id}"))
    for step in steps.values():
        for e in step.entries.values():
            row = effective.get((step.step_id, e.entry_id))
            value = row.value.strip() if row else ""
            loc = (step.step_id, e.entry_id, row.row_id if row else "")
            if not value:
                if e.required:
                    out.append(Finding("BRR001", *loc, f"required entry '{e.label}' has no value"))
                continue
            if row.unit.strip() != e.unit.strip():
                out.append(Finding("BRR004", *loc,
                                   f"unit '{row.unit.strip()}' differs from template unit '{e.unit}'"))
            if e.type == "number":
                try:
                    x = float(value)
                    if not math.isfinite(x):
                        raise ValueError
                except ValueError:
                    out.append(Finding("BRR002", *loc, f"value '{value}' is not a number"))
                    continue
                unit = f" {e.unit}" if e.unit else ""
                if _outside(x, e.low, e.high):
                    out.append(Finding("BRR002", *loc,
                                       f"value {value}{unit} outside {_range(e.low, e.high)}"))
                elif _outside(x, e.alert_low, e.alert_high):
                    out.append(Finding("BRR003", *loc, f"value {value}{unit} outside alert limits "
                                                       f"{_range(e.alert_low, e.alert_high)}"))
            elif e.type == "choice" and value not in e.options:
                out.append(Finding("BRR005", *loc,
                                   f"value '{value}' not in options {', '.join(e.options)}"))
            elif e.type == "check":
                if value not in ("yes", "no"):
                    out.append(Finding("BRR005", *loc, f"value '{value}' is not yes or no"))
                elif value == "no" and e.required:
                    out.append(Finding("BRR006", *loc, f"'{e.label}' answered no"))
    return out
