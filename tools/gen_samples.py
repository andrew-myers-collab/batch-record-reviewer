"""Write the synthetic sample template and export (stdlib, deterministic).

Usage: python tools/gen_samples.py [OUT_DIR]   (default: samples/)
All names, IDs, and values are fake.
"""
import csv
import json
import os
import sys

TEMPLATE = {
    "template_id": "MBR-DEMO-01",
    "rev": "3",
    "steps": [
        {"step_id": "S010", "seq": 10, "name": "Line clearance", "max_minutes": 30,
         "entries": [
             {"entry_id": "E011", "label": "Line clear of previous product", "type": "check", "required": True},
             {"entry_id": "E012", "label": "Previous batch documents removed", "type": "check", "required": True}],
         "signatures": {"performed": ["operator"], "verified": ["supervisor"]}},
        {"step_id": "S020", "seq": 20, "name": "Weigh", "max_minutes": 30,
         "entries": [
             {"entry_id": "E021", "label": "Active weight", "type": "number", "unit": "kg",
              "low": 9.8, "high": 10.2, "alert_low": 9.9, "alert_high": 10.1, "required": True},
             {"entry_id": "E022", "label": "Scale ID", "type": "text", "required": True},
             {"entry_id": "E023", "label": "Room temperature", "type": "number", "unit": "degC",
              "low": 15.0, "high": 25.0, "alert_low": 18.0, "alert_high": 24.0, "required": True}],
         "signatures": {"performed": ["operator", "supervisor"], "verified": ["supervisor", "qa"]}},
        {"step_id": "S030", "seq": 30, "name": "Mix", "max_minutes": 45,
         "entries": [
             {"entry_id": "E031", "label": "Mix temperature", "type": "number", "unit": "degC",
              "low": 20.0, "high": 25.0, "alert_low": 21.0, "alert_high": 24.0, "required": True},
             {"entry_id": "E032", "label": "Mix speed", "type": "number", "unit": "rpm",
              "low": 100.0, "high": 200.0, "alert_low": 120.0, "alert_high": 180.0, "required": True},
             {"entry_id": "E033", "label": "Mixer setting", "type": "choice",
              "options": ["low", "medium", "high"], "required": True},
             {"entry_id": "E034", "label": "Discharge temperature", "type": "number", "unit": "degC",
              "low": 18.0, "high": 28.0, "alert_low": 19.0, "alert_high": 27.0, "required": True}],
         "signatures": {"performed": ["operator"], "verified": ["supervisor", "qa"]}},
        {"step_id": "S040", "seq": 40, "name": "Fill line A", "max_minutes": 60,
         "entries": [
             {"entry_id": "E041", "label": "Fill weight A", "type": "number", "unit": "g",
              "low": 99.0, "high": 101.0, "alert_low": 99.5, "alert_high": 100.5, "required": True}],
         "signatures": {"performed": ["operator"], "verified": []}},
        {"step_id": "S041", "seq": 40, "name": "Fill line B", "max_minutes": 60,
         "entries": [
             {"entry_id": "E042", "label": "Fill weight B", "type": "number", "unit": "g",
              "low": 99.0, "high": 101.0, "alert_low": 99.5, "alert_high": 100.5, "required": True}],
         "signatures": {"performed": ["operator"], "verified": []}},
        {"step_id": "S050", "seq": 50, "name": "Inspect", "max_minutes": 30,
         "entries": [
             {"entry_id": "E051", "label": "Visual inspection done", "type": "check", "required": True},
             {"entry_id": "E052", "label": "Units inspected", "type": "number", "unit": "count",
              "low": 1, "high": 500, "required": True},
             {"entry_id": "E053", "label": "Inspector comment", "type": "text", "required": False}],
         "signatures": {"performed": ["operator"], "verified": ["qa", "supervisor"]}},
    ],
}

USERS = [
    ["U-OP-01", "Demo Operator 1", "operator", "2026-01-01", ""],
    ["U-OP-02", "Demo Operator 2", "operator", "2026-01-01", ""],
    ["U-SV-01", "Demo Supervisor 1", "supervisor", "2026-01-01", ""],
    ["U-QA-01", "Demo QA Reviewer 1", "qa", "2025-01-01", "2026-10-31"],
]


def build():
    """Return (batches, entries, signatures) as lists of CSV rows."""
    batches, entries, sigs = [], [], []
    counter = [0]

    def at(day, hhmm, offset="-06:00"):
        return f"2026-11-{day}T{hhmm}:00{offset}"

    def row(batch, day, step, entry, value, unit, hhmm, user="U-OP-01", corr="", note="", raw_time=None):
        counter[0] += 1
        rid = f"R{counter[0]:04d}"
        entries.append([rid, batch, step, entry, value, unit, raw_time or at(day, hhmm), user, corr, note])
        return rid

    def sig(batch, day, step, meaning, user, hhmm):
        sigs.append([batch, step, meaning, user, at(day, hhmm)])

    # DEMO-B001: clean record, no exception.
    b, d = "DEMO-B001", "02"
    batches.append([b, "MBR-DEMO-01", "3", at(d, "06:00"), at(d, "14:10")])
    row(b, d, "S010", "E011", "yes", "", "06:10")
    row(b, d, "S010", "E012", "yes", "", "06:15")
    sig(b, d, "S010", "performed", "U-OP-01", "06:20")
    sig(b, d, "S010", "verified", "U-SV-01", "06:25")
    row(b, d, "S020", "E021", "10.02", "kg", "06:40")
    row(b, d, "S020", "E022", "SCALE-DEMO-07", "", "06:42")
    row(b, d, "S020", "E023", "21.5", "degC", "06:45")
    sig(b, d, "S020", "performed", "U-OP-01", "06:50")
    sig(b, d, "S020", "verified", "U-SV-01", "06:55")
    row(b, d, "S030", "E031", "22.8", "degC", "07:10")
    row(b, d, "S030", "E032", "150", "rpm", "07:20")
    row(b, d, "S030", "E033", "medium", "", "07:30")
    row(b, d, "S030", "E034", "23.0", "degC", "07:40")
    sig(b, d, "S030", "performed", "U-OP-01", "07:45")
    sig(b, d, "S030", "verified", "U-SV-01", "07:50")
    row(b, d, "S040", "E041", "100.1", "g", "08:10")
    row(b, d, "S041", "E042", "99.9", "g", "08:12", user="U-OP-02")
    sig(b, d, "S040", "performed", "U-OP-01", "08:40")
    sig(b, d, "S041", "performed", "U-OP-02", "08:41")
    row(b, d, "S050", "E051", "yes", "", "09:00")
    row(b, d, "S050", "E052", "240", "count", "09:10")
    sig(b, d, "S050", "performed", "U-OP-01", "09:20")
    sig(b, d, "S050", "verified", "U-SV-01", "09:30")

    # DEMO-B002: value, unit, choice, signature, and correction exceptions.
    b, d = "DEMO-B002", "04"
    batches.append([b, "MBR-DEMO-01", "3", at(d, "06:00"), at(d, "14:00")])
    row(b, d, "S010", "E011", "yes", "", "06:10")
    row(b, d, "S010", "E012", "yes", "", "06:15")
    sig(b, d, "S010", "performed", "U-OP-01", "06:20")
    sig(b, d, "S010", "verified", "U-SV-01", "06:25")
    row(b, d, "S020", "E021", "10.05", "kg", "06:40")
    row(b, d, "S020", "E022", "SCALE-DEMO-07", "", "06:42")
    row(b, d, "S020", "E023", "24.5", "degC", "06:45")              # BRR003
    sig(b, d, "S020", "performed", "U-SV-01", "06:50")               # BRR022 (same user)
    sig(b, d, "S020", "verified", "U-SV-01", "06:55")
    row(b, d, "S030", "E031", "26.4", "degC", "07:10")              # BRR002
    row(b, d, "S030", "E032", "150", "rpm", "07:20")
    row(b, d, "S030", "E033", "maybe", "", "07:30")                 # BRR005
    row(b, d, "S030", "E034", "22.0", "C", "07:40")                 # BRR004
    sig(b, d, "S030", "performed", "U-OP-01", "07:45")               # BRR021 (no verifier)
    row(b, d, "S040", "E041", "100.0", "g", "08:10")
    orig = row(b, d, "S041", "E042", "100.4", "g", "08:12", user="U-OP-02")
    row(b, d, "S041", "E042", "100.2", "g", "08:20", user="U-OP-02", corr=orig)  # BRR030, BRR031
    sig(b, d, "S040", "performed", "U-OP-01", "08:40")
    sig(b, d, "S041", "performed", "U-OP-02", "08:41")
    row(b, d, "S050", "E051", "yes", "", "09:00", note="Minor scuff on two outer cartons")  # BRR050
    # E052 has no row: BRR001
    sig(b, d, "S050", "performed", "U-OP-01", "09:20")
    sig(b, d, "S050", "verified", "U-SV-01", "09:30")

    # DEMO-B003: order, time, signer, user, and chain exceptions.
    b, d = "DEMO-B003", "03"
    batches.append([b, "MBR-DEMO-01", "2", at(d, "06:00"), at(d, "14:00")])  # BRR040
    row(b, d, "S010", "E011", "yes", "", "06:10")
    row(b, d, "S010", "E012", "yes", "", "06:20")
    sig(b, d, "S010", "performed", "U-OP-01", "06:15")               # BRR023
    sig(b, d, "S010", "verified", "U-SV-01", "06:25")
    row(b, d, "S020", "E021", "10.00", "kg", "07:00")
    row(b, d, "S020", "E022", "SCALE-DEMO-07", "", "07:05")
    row(b, d, "S020", "E023", "21.0", "degC", "07:20")
    row(b, d, "S020", "E021", "10.01", "kg", "07:25", corr="R9999",
        note="Scale reading entered again")                          # BRR032, BRR031
    sig(b, d, "S020", "performed", "U-OP-01", "07:30")
    sig(b, d, "S020", "verified", "U-SV-01", "07:35")
    row(b, d, "S030", "E031", "22.0", "degC", "07:15")              # BRR010 (before S020 ends)
    row(b, d, "S030", "E032", "150", "rpm", "07:30")
    row(b, d, "S030", "E033", "medium", "", "07:45")
    row(b, d, "S030", "E034", "23.0", "degC", "08:05")              # BRR012 (50 min)
    sig(b, d, "S030", "performed", "U-OP-01", "08:10")
    sig(b, d, "S030", "verified", "U-QA-01", "08:15")                # BRR025 (inactive)
    row(b, d, "S040", "E041", "100.0", "g", "", raw_time="2026-11-03T08:30:00")  # BRR013
    row(b, d, "S041", "E042", "100.0", "g", "08:32", user="U-OP-09")  # BRR026
    sig(b, d, "S040", "performed", "U-OP-01", "08:50")
    sig(b, d, "S041", "performed", "U-OP-02", "08:50")
    row(b, d, "S050", "E051", "yes", "", "13:00")
    orig = row(b, d, "S050", "E052", "240", "count", "13:20")
    sig(b, d, "S050", "performed", "U-OP-01", "13:25")
    sig(b, d, "S050", "verified", "U-SV-01", "13:40")
    row(b, d, "S050", "E052", "238", "count", "14:20", corr=orig,
        note="Recount of inspected units")                           # BRR011, BRR024, BRR031
    return batches, entries, sigs


def _write_csv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def generate(out_dir):
    export = os.path.join(out_dir, "export")
    os.makedirs(export, exist_ok=True)
    with open(os.path.join(out_dir, "template.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(TEMPLATE, indent=2) + "\n")
    batches, entries, sigs = build()
    _write_csv(os.path.join(export, "batches.csv"),
               ["batch_id", "template_id", "template_rev", "started_at", "closed_at"], batches)
    _write_csv(os.path.join(export, "entries.csv"),
               ["row_id", "batch_id", "step_id", "entry_id", "value", "unit", "recorded_at",
                "user_id", "correction_of", "note"], entries)
    _write_csv(os.path.join(export, "signatures.csv"),
               ["batch_id", "step_id", "meaning", "user_id", "signed_at"], sigs)
    _write_csv(os.path.join(export, "users.csv"),
               ["user_id", "display_name", "roles", "active_from", "active_to"], USERS)


if __name__ == "__main__":
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    generate(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "samples"))
