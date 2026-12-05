# batch-record-reviewer

[![ci](https://github.com/andrew-myers-collab/batch-record-reviewer/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/batch-record-reviewer/actions/workflows/ci.yml)

## Problem

A reviewer of an electronic batch record must read every entry to find the few that matter: a missing value, a value out of limits, a step done out of order, or a signature by the wrong person or at the wrong time. This tool reads a batch record export (CSV) and its master template (JSON), runs a fixed list of checks, and prints only the exceptions with their location. The reviewer can then spend time on those exceptions. A person reviews the record and makes the release decision; the tool does not.

## Quick start

Python 3.12 or later. Standard library only. No install step.

```
python tools/gen_samples.py                                              # write samples/ (already committed)
python -m brr review --template samples/template.json --data samples/export   # demo, exit code 1
python -m brr review --template samples/template.json --data samples/export --batch DEMO-B001   # exit 0
python -m brr summary --template samples/template.json --data samples/export
python -m brr checks
python -m unittest discover -s tests -t .
```

Commands:

- `review --template FILE.json --data DIR [--batch ID] [--min-severity info|warning|error] [--format text|json|csv|md] [--out FILE]`
- `summary --template FILE.json --data DIR [--format text|json]`
- `checks`

Exit codes: 0 when no exception at warning or error level is shown; 1 when at least one is shown; 2 on an input error (BRR090, message on stderr). `--min-severity` filters the list, the counts, and the exit code.

## Input files

Template (`template.json`), one step shown:

```json
{"template_id": "MBR-DEMO-01", "rev": "3", "steps": [
  {"step_id": "S030", "seq": 30, "name": "Mix", "max_minutes": 45,
   "entries": [{"entry_id": "E031", "label": "Mix temperature", "type": "number", "unit": "degC",
                "low": 20.0, "high": 25.0, "alert_low": 21.0, "alert_high": 24.0, "required": true}],
   "signatures": {"performed": ["operator"], "verified": ["supervisor", "qa"]}}]}
```

Entry `type` is `number`, `text`, `choice` (with `options`), or `check` (`yes` or `no`). An empty `verified` list means no verification is necessary. Steps with equal `seq` can run in parallel.

Export folder (CSV, UTF-8, header row; extra columns are ignored; a missing column gives BRR090):

| File | Columns | Example |
|---|---|---|
| `batches.csv` | `batch_id,template_id,template_rev,started_at,closed_at` | `DEMO-B001,MBR-DEMO-01,3,2026-11-02T06:00:00-06:00,2026-11-02T14:10:00-06:00` |
| `entries.csv` | `row_id,batch_id,step_id,entry_id,value,unit,recorded_at,user_id,correction_of,note` | `R0006,DEMO-B001,S030,E031,22.8,degC,2026-11-02T07:10:00-06:00,U-OP-01,,` |
| `signatures.csv` | `batch_id,step_id,meaning,user_id,signed_at` (`meaning` is `performed` or `verified`) | `DEMO-B001,S030,performed,U-OP-01,2026-11-02T07:45:00-06:00` |
| `users.csv` | `user_id,display_name,roles,active_from,active_to` (`roles` joined by `;`, blank `active_to` = open) | `U-QA-01,Demo QA Reviewer 1,qa,2025-01-01,2026-10-31` |

Times are ISO 8601 with a UTC offset (`Z` is accepted). A plain date in `users.csv` covers the full UTC day, so `active_to` 2026-10-31 ends at 2026-11-01T00:00Z.

## Check table

Each check fires once per object named. Checks run in ID order. JSON output lists every ID in `checks_run`. Exceptions sort by step `seq`, step, entry, then ID; batch-level exceptions come first and steps that are not in the template come last.

| ID | Severity | Fires when |
|---|---|---|
| BRR001 | error | A required entry has no effective value (no row, or an empty value). |
| BRR002 | error | A `number` effective value is not a number, or is outside `low..high` (inclusive). |
| BRR003 | warning | A `number` effective value is inside `low..high` but outside `alert_low..alert_high`. |
| BRR004 | error | The unit of the effective row differs from the template unit (exact text after trim). |
| BRR005 | error | A `choice` value is not in `options`, or a `check` value is not `yes` or `no`. |
| BRR006 | warning | A required `check` entry is answered `no`. |
| BRR007 | warning | A row names a step or an entry that is not in the template (once per row). |
| BRR010 | error | For a step with `seq` s, its earliest original entry time is earlier than the latest original entry time of all steps at the next lower `seq` value used by any step. |
| BRR011 | error | An entry or signature time is before `started_at` or after `closed_at` of the batch. |
| BRR012 | warning | The last minus the first original entry time of a step is above `max_minutes`. |
| BRR013 | error | A batch, entry, or signature time has no UTC offset or is not ISO 8601. That row takes no part in time checks. |
| BRR020 | error | A step that has rows has no `performed` signature. |
| BRR021 | error | The template asks for verification of a step and no `verified` signature exists. |
| BRR022 | error | The same `user_id` signed `performed` and `verified` for one step. |
| BRR023 | error | A signature is earlier than the last original (not correction) entry of its step. |
| BRR024 | warning | A correction is recorded after the latest `verified` signature of its step (the signature may not cover it). |
| BRR025 | error | A signer is not in `users.csv`, has no template role for that meaning, or is not active at `signed_at`. |
| BRR026 | error | An entry `user_id` is not in `users.csv`, or is not active at `recorded_at`. |
| BRR030 | error | A correction has an empty `note` (no reason). |
| BRR031 | info | A step has 1 or more corrections (the message gives the count). |
| BRR032 | error | `correction_of` names an unknown row, a row of another batch, step, or entry, or a row chain that loops back to this row. |
| BRR040 | error | The batch `template_id` or `template_rev` differs from the template file. |
| BRR050 | info | An original (not correction) row has a `note`; the reviewer should read the text. |
| BRR090 | error | Input error: bad JSON, missing file or column, duplicate `row_id` or `batch_id`, template step IDs (or entry IDs in a step) not unique, unknown entry type, unknown `--batch`. Exit 2. |

## Corrections and effective values

A correction row has `correction_of` set to the `row_id` that it replaces. Chains can be several rows long (R1 <- R6 <- R7). The effective value of an entry is the last row of its chain: the row that no good correction replaces. When more than one row is left for an entry (for example, two original rows), the last row in file order is the effective one. A correction with a bad link (BRR032) does not replace its target. Value checks BRR001 to BRR006 look only at the effective value.

## Sample output

Real output of `python -m brr review --template samples/template.json --data samples/export` (exit code 1):

```
Batch DEMO-B001  template MBR-DEMO-01 rev 3  started 2026-11-02T06:00:00-06:00  closed 2026-11-02T14:10:00-06:00
(no exceptions)
steps: 6, steps with exceptions: 0, exceptions: 0 error, 0 warning, 0 info
Exceptions only. A qualified person reviews the record and makes the release decision.

Batch DEMO-B002  template MBR-DEMO-01 rev 3  started 2026-11-04T06:00:00-06:00  closed 2026-11-04T14:00:00-06:00
[S020 Weigh]
BRR022 error    DEMO-B002  S020  U-SV-01 signed both performed and verified
BRR003 warning  DEMO-B002  S020/E023  value 24.5 degC outside alert limits 18.0..24.0
[S030 Mix]
BRR021 error    DEMO-B002  S030  no verified signature; template asks for supervisor or qa
BRR002 error    DEMO-B002  S030/E031  value 26.4 degC outside 20.0..25.0
BRR005 error    DEMO-B002  S030/E033  value 'maybe' not in options low, medium, high
BRR004 error    DEMO-B002  S030/E034  unit 'C' differs from template unit 'degC'
[S041 Fill line B]
BRR031 info     DEMO-B002  S041  1 correction(s) in step
BRR030 error    DEMO-B002  S041/E042  correction of R0024 has no note (no reason given)
[S050 Inspect]
BRR050 info     DEMO-B002  S050/E051  note: Minor scuff on two outer cartons
BRR001 error    DEMO-B002  S050/E052  required entry 'Units inspected' has no value
steps: 6, steps with exceptions: 4, exceptions: 7 error, 1 warning, 2 info
Exceptions only. A qualified person reviews the record and makes the release decision.

Batch DEMO-B003  template MBR-DEMO-01 rev 2  started 2026-11-03T06:00:00-06:00  closed 2026-11-03T14:00:00-06:00
[batch]
BRR040 error    DEMO-B003  -  batch uses template MBR-DEMO-01 rev 2; file is MBR-DEMO-01 rev 3
[S010 Line clearance]
BRR023 error    DEMO-B003  S010  performed signature by U-OP-01 at 2026-11-03T06:15:00-06:00 is before the last entry R0028 at 2026-11-03T06:20:00-06:00
[S020 Weigh]
BRR031 info     DEMO-B003  S020  1 correction(s) in step
BRR032 error    DEMO-B003  S020/E021  correction_of R9999 is an unknown row
[S030 Mix]
BRR010 error    DEMO-B003  S030  first entry 2026-11-03T07:15:00-06:00 (R0033) is before the last entry of seq 20: 2026-11-03T07:20:00-06:00 (S020 R0031)
BRR012 warning  DEMO-B003  S030  step took 50 min, above max 45 min
BRR025 error    DEMO-B003  S030  verified signer U-QA-01 is not active at 2026-11-03T08:15:00-06:00
[S040 Fill line A]
BRR013 error    DEMO-B003  S040/E041  recorded_at '2026-11-03T08:30:00' has no UTC offset
[S041 Fill line B]
BRR026 error    DEMO-B003  S041/E042  user U-OP-09 is not in users.csv
[S050 Inspect]
BRR031 info     DEMO-B003  S050  1 correction(s) in step
BRR011 error    DEMO-B003  S050/E052  recorded_at 2026-11-03T14:20:00-06:00 is after batch close 2026-11-03T14:00:00-06:00
BRR024 warning  DEMO-B003  S050/E052  correction at 2026-11-03T14:20:00-06:00 is after the verified signature; the signature may not cover it
steps: 6, steps with exceptions: 6, exceptions: 8 error, 2 warning, 2 info
Exceptions only. A qualified person reviews the record and makes the release decision.

batches: 3, with exceptions: 2
```

Expected exceptions per sample batch (also held in `tests/test_samples.py::test_demo_exceptions`):

- `DEMO-B001`: none.
- `DEMO-B002`: BRR022 S020, BRR003 S020/E023, BRR021 S030, BRR002 S030/E031, BRR005 S030/E033, BRR004 S030/E034, BRR031 S041, BRR030 S041/E042, BRR050 S050/E051, BRR001 S050/E052.
- `DEMO-B003`: BRR040, BRR023 S010, BRR031 S020, BRR032 S020/E021, BRR010 S030, BRR012 S030, BRR025 S030, BRR013 S040/E041, BRR026 S041/E042, BRR031 S050, BRR011 S050/E052, BRR024 S050/E052. The two BRR031 lines are not separately planted: they follow from the planted corrections for BRR032 and BRR024.

Other formats: `--format json` gives a list with one object per batch (`batch_id`, `template`, `checks_run`, `exceptions`, `counts`, `notice`; sorted keys). `--format csv` gives one row per exception and one `NOTICE` row per batch. `--format md` gives one section and table per batch for a review record. Every format carries the fixed notice line in every batch section.

## What the tool does not do

- **It makes no release, disposition, or "pass" decision, and it does not rank batches.**
- No audit trail analysis beyond the correction chain.
- No equipment, material, or yield reconciliation.
- No calculation checks (formulas inside the record).
- No electronic signature creation, password checks, or identity checks.
- No MES, LIMS, or database connection.
- No PDF or scanned paper records.
- No training record checks other than role and active dates.
- No trend analysis across batches.

## Design notes

- UTC compare: every time is parsed with `datetime.fromisoformat` and converted to UTC before a compare. A local clock that jumps back at a DST change does not cause a false BRR010. A time with no offset gives BRR013 and is left out of time checks, because its instant is not known.
- Parallel steps: steps with equal `seq` form one group. BRR010 compares a step only with the next lower `seq` group, so S040 and S041 can overlap.
- Original rows for order and duration: BRR010, BRR012, and BRR023 use original rows only. A late correction is reported by BRR024 and BRR031; it does not also make a step look late or long.
- Exceptions only: the output lists what needs a person's attention, with the batch, step, entry, and row. A clean batch shows "(no exceptions)", not a positive result. The fixed line at the end of each batch section says who makes the decision.
- Sample users: S020 allows `operator` or `supervisor` to sign `performed`, so the DEMO-B002 same-user case (U-SV-01) gives BRR022 and no role exception.
- Standard library only (`csv`, `json`, `datetime`, `argparse`, `unittest`).

## Limits

- One template file per run. Batches made to another template revision get BRR040 and are still checked against the given file.
- Values compare as exact text after trim (`yes` is not `Yes`). Number limits use float compare.
- The tool reads only the columns named above. It does not check that `display_name` matches a signature manifestation.

## References

- 21 CFR 211.188 (batch production and control records) and 211.192 (production record review), current eCFR: the kinds of entries and the review that this tool supports.
- 21 CFR Part 11, sections 11.10 and 11.50 (signature manifestation: printed name, date and time, meaning): the signature fields that the checks read. The tool does not create or verify electronic signatures.
- PIC/S PI 041-1, Good Practices for Data Management and Integrity in Regulated GMP/GDP Environments (1 July 2021): ALCOA+ ideas behind the time, user, and correction checks.
- EudraLex Volume 4, Annex 11 Computerised Systems (2011 text in force; a revised draft was published for consultation on 7 July 2025; final status not confirmed).
- IEC 61512-1:2026, Batch control, Part 1: Models and terminology (second edition, February 2026): step and procedure terms only.
- ISO 13485:2016 clause 4.2.5 (control of records) and 21 CFR Part 820 QMSR (effective 2 February 2026) for device production records.

The tool does not claim conformance with Part 11, Annex 11, or GMP. Each check above says what it looks at.

All data is synthetic. This tool supports a review; it does not replace it.
