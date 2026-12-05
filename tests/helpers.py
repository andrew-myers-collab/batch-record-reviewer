"""Small synthetic fixture: write a template and export to a temp folder and review it."""
import copy
import csv
import json
import os
import tempfile

from brr import report
from brr.load import COLUMNS, load_export, load_template

TEMPLATE = {
    "template_id": "T-DEMO", "rev": "1",
    "steps": [
        {"step_id": "S010", "seq": 10, "name": "Prep", "max_minutes": 30,
         "entries": [
             {"entry_id": "E011", "label": "Temp", "type": "number", "unit": "degC",
              "low": 20.0, "high": 25.0, "alert_low": 21.0, "alert_high": 24.0, "required": True},
             {"entry_id": "E012", "label": "Clean", "type": "check", "required": True},
             {"entry_id": "E013", "label": "Mode", "type": "choice", "options": ["a", "b"], "required": True},
             {"entry_id": "E014", "label": "Comment", "type": "text", "required": False}],
         "signatures": {"performed": ["operator"], "verified": ["supervisor"]}},
        {"step_id": "S020", "seq": 20, "name": "Fill A", "max_minutes": 30,
         "entries": [{"entry_id": "E021", "label": "Weight A", "type": "number", "unit": "kg",
                      "low": 4.0, "high": 6.0, "required": True}],
         "signatures": {"performed": ["operator"], "verified": ["supervisor"]}},
        {"step_id": "S021", "seq": 20, "name": "Fill B", "max_minutes": 30,
         "entries": [{"entry_id": "E022", "label": "Weight B", "type": "number", "unit": "kg",
                      "low": 4.0, "high": 6.0, "required": True}],
         "signatures": {"performed": ["operator"], "verified": ["supervisor"]}},
    ],
}


def ts(hhmm, day="02", offset="+00:00"):
    return f"2026-11-{day}T{hhmm}:00{offset}"


def row(rid, step, entry, value, unit, hhmm, user="U1", corr="", note="", batch="B1"):
    return {"row_id": rid, "batch_id": batch, "step_id": step, "entry_id": entry, "value": value,
            "unit": unit, "recorded_at": ts(hhmm) if ":" in hhmm and len(hhmm) == 5 else hhmm,
            "user_id": user, "correction_of": corr, "note": note}


def sig(step, meaning, user, hhmm, batch="B1"):
    return {"batch_id": batch, "step_id": step, "meaning": meaning, "user_id": user,
            "signed_at": ts(hhmm) if len(hhmm) == 5 else hhmm}


def base():
    """A clean batch with no exception."""
    return {
        "batches.csv": [{"batch_id": "B1", "template_id": "T-DEMO", "template_rev": "1",
                         "started_at": ts("06:00"), "closed_at": ts("12:00")}],
        "entries.csv": [
            row("R1", "S010", "E011", "22.0", "degC", "06:10"),
            row("R2", "S010", "E012", "yes", "", "06:12"),
            row("R3", "S010", "E013", "a", "", "06:14"),
            row("R4", "S020", "E021", "5.0", "kg", "07:00"),
            row("R5", "S021", "E022", "5.0", "kg", "07:05"),
        ],
        "signatures.csv": [
            sig("S010", "performed", "U1", "06:20"), sig("S010", "verified", "U2", "06:25"),
            sig("S020", "performed", "U1", "07:10"), sig("S020", "verified", "U2", "07:15"),
            sig("S021", "performed", "U1", "07:10"), sig("S021", "verified", "U2", "07:15"),
        ],
        "users.csv": [
            {"user_id": "U1", "display_name": "Demo Operator 1", "roles": "operator",
             "active_from": "2026-01-01", "active_to": ""},
            {"user_id": "U2", "display_name": "Demo Supervisor 1", "roles": "supervisor",
             "active_from": "2026-01-01", "active_to": ""},
            {"user_id": "U3", "display_name": "Demo Supervisor 2", "roles": "supervisor",
             "active_from": "2025-01-01", "active_to": "2026-10-31"},
        ],
    }


def write(folder, data, template=None):
    os.makedirs(os.path.join(folder, "export"), exist_ok=True)
    tpath = os.path.join(folder, "template.json")
    with open(tpath, "w", encoding="utf-8") as f:
        json.dump(template if template is not None else TEMPLATE, f)
    for name, rows in data.items():
        with open(os.path.join(folder, "export", name), "w", encoding="utf-8", newline="") as f:
            cols = list(rows[0].keys()) if rows else COLUMNS[name]
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)
    return tpath, os.path.join(folder, "export")


def review(data, template=None, batch="B1"):
    """Return the findings for one batch as a list of Finding objects."""
    with tempfile.TemporaryDirectory() as tmp:
        tpath, epath = write(tmp, data, template)
        t, e = load_template(tpath), load_export(epath)
    b = next(x for x in e.batches if x.batch_id == batch)
    return report.review_batch(t, e, b)


def ids(found):
    return [f.id for f in found]


def template_copy():
    return copy.deepcopy(TEMPLATE)
