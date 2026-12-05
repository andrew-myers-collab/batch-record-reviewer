"""Run all checks on a batch and format the exception list."""
import csv
import io
import json

from . import corrections, entries, order, signatures, times
from .model import (CHECK_IDS, CHECKS, FIXED_LINE, SEVERITY_RANK, Context,
                    Finding, InputError)


def review_batch(template, export, batch):
    """Return the sorted list of findings for one batch."""
    ctx = Context(template, batch,
                  rows=[r for r in export.rows if r.batch_id == batch.batch_id],
                  signatures=[s for s in export.signatures if s.batch_id == batch.batch_id],
                  users=export.users,
                  all_rows={r.row_id: r for r in export.rows})
    corr_findings, effective = corrections.analyze(ctx)
    found = entries.check(ctx, effective)
    found += order.check(ctx)
    found += times.check(ctx)
    found += signatures.check(ctx)
    found += corr_findings
    if (batch.template_id, batch.template_rev) != (template.template_id, template.rev):
        found.append(Finding("BRR040", message=(
            f"batch uses template {batch.template_id} rev {batch.template_rev}; "
            f"file is {template.template_id} rev {template.rev}")))
    return sort_findings(template, found)


def sort_findings(template, found):
    def key(f):
        if not f.step_id:
            seq = -1  # batch level first
        elif f.step_id in template.steps:
            seq = template.steps[f.step_id].seq
        else:
            seq = float("inf")  # steps not in the template last
        return (seq, f.step_id, f.entry_id, f.id, f.row_id, f.message)
    return sorted(found, key=key)


def filter_min(found, min_severity):
    rank = SEVERITY_RANK[min_severity]
    return [f for f in found if SEVERITY_RANK[f.severity] >= rank]


def counts(found):
    c = {"error": 0, "warning": 0, "info": 0}
    for f in found:
        c[f.severity] += 1
    return c


def has_problem(found):
    return any(f.severity in ("warning", "error") for f in found)


def run(template, export, batch_id=None, min_severity="info"):
    """Return a list of (batch, findings) pairs."""
    batches = export.batches
    if batch_id is not None:
        batches = [b for b in batches if b.batch_id == batch_id]
        if not batches:
            raise InputError(f"batch {batch_id} is not in batches.csv")
    return [(b, filter_min(review_batch(template, export, b), min_severity)) for b in batches]


# ---------- formats ----------

def _loc(f):
    if not f.step_id:
        return "-"
    return f"{f.step_id}/{f.entry_id}" if f.entry_id else f.step_id


def line(batch_id, f):
    return f"{f.id} {f.severity:<8} {batch_id}  {_loc(f)}  {f.message}"


def _count_line(template, found):
    c = counts(found)
    with_exc = len({f.step_id for f in found if f.step_id in template.steps})
    return (f"steps: {len(template.steps)}, steps with exceptions: {with_exc}, "
            f"exceptions: {c['error']} error, {c['warning']} warning, {c['info']} info")


def _group_name(template, step_id):
    if not step_id:
        return "batch"
    step = template.steps.get(step_id)
    return f"{step_id} {step.name}" if step else f"{step_id} (not in template)"


def _footer(results):
    n = sum(1 for _, found in results if found)
    return f"batches: {len(results)}, with exceptions: {n}"


def to_text(template, results):
    out = []
    for b, found in results:
        out.append(f"Batch {b.batch_id}  template {b.template_id} rev {b.template_rev}  "
                   f"started {b.started_at}  closed {b.closed_at}")
        group = None
        for f in found:
            if f.step_id != group:
                group = f.step_id
                out.append(f"[{_group_name(template, group)}]")
            out.append(line(b.batch_id, f))
        if not found:
            out.append("(no exceptions)")
        out.append(_count_line(template, found))
        out.append(FIXED_LINE)
        out.append("")
    out.append(_footer(results))
    return "\n".join(out) + "\n"


def to_json(template, results):
    data = []
    for b, found in results:
        c = counts(found)
        c["steps"] = len(template.steps)
        c["steps_with_exceptions"] = len({f.step_id for f in found if f.step_id in template.steps})
        data.append({
            "batch_id": b.batch_id,
            "template": {"id": template.template_id, "rev": template.rev},
            "checks_run": list(CHECK_IDS),
            "exceptions": [{"id": f.id, "severity": f.severity, "step_id": f.step_id,
                            "entry_id": f.entry_id, "row_id": f.row_id, "message": f.message}
                           for f in found],
            "counts": c,
            "notice": FIXED_LINE,
        })
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def to_csv(template, results):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["batch_id", "id", "severity", "step_id", "entry_id", "row_id", "message"])
    for b, found in results:
        for f in found:
            w.writerow([b.batch_id, f.id, f.severity, f.step_id, f.entry_id, f.row_id, f.message])
        w.writerow([b.batch_id, "NOTICE", "", "", "", "", FIXED_LINE])
    return buf.getvalue()


def to_md(template, results):
    out = ["# Batch record review: exceptions", ""]
    for b, found in results:
        out += [f"## {b.batch_id}", "",
                f"Template {b.template_id} rev {b.template_rev}. "
                f"Started {b.started_at}, closed {b.closed_at}.", ""]
        if found:
            out += ["| ID | Severity | Step | Entry | Row | Message |",
                    "|---|---|---|---|---|---|"]
            for f in found:
                msg = f.message.replace("|", "\\|")
                out.append(f"| {f.id} | {f.severity} | {f.step_id} | {f.entry_id} | {f.row_id} | {msg} |")
        else:
            out.append("No exceptions found.")
        out += ["", _count_line(template, found), "", f"**{FIXED_LINE}**", ""]
    out.append(_footer(results))
    return "\n".join(out) + "\n"


FORMATS = {"text": to_text, "json": to_json, "csv": to_csv, "md": to_md}


# ---------- summary ----------

def summary_rows(template, export):
    rows = []
    for b in export.batches:
        found = review_batch(template, export, b)
        brows = [r for r in export.rows if r.batch_id == b.batch_id]
        rows.append({"batch_id": b.batch_id,
                     "steps": len({r.step_id for r in brows if r.step_id in template.steps}),
                     "entries": len(brows),
                     "corrections": sum(1 for r in brows if r.correction_of),
                     **counts(found)})
    return rows


def summary_text(rows):
    out = [f"{r['batch_id']}  steps: {r['steps']}  entries: {r['entries']}  "
           f"corrections: {r['corrections']}  error: {r['error']}  warning: {r['warning']}  "
           f"info: {r['info']}" for r in rows]
    n = sum(1 for r in rows if r["error"] or r["warning"] or r["info"])
    out += [f"batches: {len(rows)}, with exceptions: {n}", FIXED_LINE]
    return "\n".join(out) + "\n"


def summary_json(rows):
    return json.dumps([dict(r, notice=FIXED_LINE) for r in rows], indent=2, sort_keys=True) + "\n"


def checks_text():
    return "\n".join(f"{cid}  {sev:<8} {text}" for cid, sev, text in CHECKS) + "\n"
