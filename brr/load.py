"""Load the master template (JSON) and the export folder (CSV)."""
import csv
import json
import os

from . import times
from .model import (Batch, EntryDef, Export, InputError, Row, Signature, Step,
                    Template, User)

COLUMNS = {
    "batches.csv": ["batch_id", "template_id", "template_rev", "started_at", "closed_at"],
    "entries.csv": ["row_id", "batch_id", "step_id", "entry_id", "value", "unit",
                    "recorded_at", "user_id", "correction_of", "note"],
    "signatures.csv": ["batch_id", "step_id", "meaning", "user_id", "signed_at"],
    "users.csv": ["user_id", "display_name", "roles", "active_from", "active_to"],
}
ENTRY_TYPES = {"number", "text", "choice", "check"}


def _num(value, where):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InputError(f"{where} must be a number")
    return value


def load_template(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except OSError as e:
        raise InputError(f"cannot read template {path}: {e.strerror}")
    except json.JSONDecodeError as e:
        raise InputError(f"bad JSON in template {path}: {e}")
    try:
        steps = {}
        for s in data["steps"]:
            sid = str(s["step_id"])
            if sid in steps:
                raise InputError(f"template step ID {sid} is not unique")
            entries = {}
            for e in s.get("entries", []):
                eid = str(e["entry_id"])
                if eid in entries:
                    raise InputError(f"template entry ID {eid} in step {sid} is not unique")
                if e["type"] not in ENTRY_TYPES:
                    raise InputError(f"template entry {sid}/{eid} has unknown type {e['type']!r}")
                where = f"template entry {sid}/{eid}"
                entries[eid] = EntryDef(
                    entry_id=eid, label=e.get("label", ""), type=e["type"],
                    unit=e.get("unit") or "",
                    low=_num(e.get("low"), where + " low"),
                    high=_num(e.get("high"), where + " high"),
                    alert_low=_num(e.get("alert_low"), where + " alert_low"),
                    alert_high=_num(e.get("alert_high"), where + " alert_high"),
                    required=bool(e.get("required", False)),
                    options=[str(o) for o in e.get("options", [])])
            sig = s.get("signatures", {})
            steps[sid] = Step(step_id=sid, seq=int(s["seq"]), name=s.get("name", ""),
                              max_minutes=_num(s.get("max_minutes"), f"template step {sid} max_minutes"),
                              entries=entries, performed=list(sig.get("performed", [])),
                              verified=list(sig.get("verified", [])))
        return Template(str(data["template_id"]), str(data["rev"]), steps)
    except InputError:
        raise
    except (KeyError, TypeError, ValueError) as e:
        raise InputError(f"template {path} has a bad or missing field: {e}")


def _read_csv(folder, name):
    path = os.path.join(folder, name)
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            header = reader.fieldnames or []
            missing = [c for c in COLUMNS[name] if c not in header]
            if missing:
                raise InputError(f"{name} is missing column(s): {', '.join(missing)}")
            # Keep only known columns; ignore extra ones.
            return [{c: (row.get(c) or "").strip() for c in COLUMNS[name]} for row in reader]
    except OSError:
        raise InputError(f"missing file {path}")


def load_export(folder):
    if not os.path.isdir(folder):
        raise InputError(f"export folder {folder} not found")
    batches, seen = [], set()
    for d in _read_csv(folder, "batches.csv"):
        if d["batch_id"] in seen:
            raise InputError(f"duplicate batch_id {d['batch_id']} in batches.csv")
        seen.add(d["batch_id"])
        batches.append(Batch(**d, start_t=times.to_utc(d["started_at"]),
                             close_t=times.to_utc(d["closed_at"])))
    rows, ids = [], set()
    for d in _read_csv(folder, "entries.csv"):
        if d["row_id"] in ids:
            raise InputError(f"duplicate row_id {d['row_id']} in entries.csv")
        ids.add(d["row_id"])
        rows.append(Row(**d, t=times.to_utc(d["recorded_at"])))
    sigs = [Signature(**d, t=times.to_utc(d["signed_at"]))
            for d in _read_csv(folder, "signatures.csv")]
    users = {}
    for d in _read_csv(folder, "users.csv"):
        try:
            users[d["user_id"]] = User(
                d["user_id"], d["display_name"],
                [r.strip() for r in d["roles"].split(";") if r.strip()],
                times.parse_active(d["active_from"]),
                times.parse_active(d["active_to"], end=True))
        except ValueError as e:
            raise InputError(f"users.csv user {d['user_id']}: {e}")
    return Export(batches, rows, sigs, users)
