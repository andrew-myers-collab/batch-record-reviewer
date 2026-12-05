"""Data classes, the check table, and the fixed notice line."""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

FIXED_LINE = ("Exceptions only. A qualified person reviews the record "
              "and makes the release decision.")

SEVERITY_RANK = {"info": 0, "warning": 1, "error": 2}

# ID, severity, one-line text. Checks run in this order.
CHECKS = [
    ("BRR001", "error", "required entry has no effective value (no row, or empty value)"),
    ("BRR002", "error", "number value is not a number, or is outside low..high (inclusive)"),
    ("BRR003", "warning", "number value is inside low..high but outside alert_low..alert_high"),
    ("BRR004", "error", "unit differs from the template unit (exact text after trim)"),
    ("BRR005", "error", "choice value not in options, or check value not yes or no"),
    ("BRR006", "warning", "required check entry answered no"),
    ("BRR007", "warning", "row for a step or entry that is not in the template"),
    ("BRR010", "error", "step starts before the last entry of the previous seq group"),
    ("BRR011", "error", "entry or signature time before batch start or after batch close"),
    ("BRR012", "warning", "last minus first entry time of a step is above max_minutes"),
    ("BRR013", "error", "time has no UTC offset, or is not ISO 8601"),
    ("BRR020", "error", "step with rows has no performed signature"),
    ("BRR021", "error", "template asks for verification and no verified signature exists"),
    ("BRR022", "error", "same user signed performed and verified for one step"),
    ("BRR023", "error", "signature is earlier than the last original entry of its step"),
    ("BRR024", "warning", "correction recorded after the verified signature of its step"),
    ("BRR025", "error", "signer unknown, without a template role for the meaning, or not active"),
    ("BRR026", "error", "entry user unknown or not active at recorded_at"),
    ("BRR030", "error", "correction with an empty note (no reason)"),
    ("BRR031", "info", "count of corrections in a step (1 or more)"),
    ("BRR032", "error", "correction_of names an unknown row, a row of another batch, step, or entry, or a loop"),
    ("BRR040", "error", "batch template_id or template_rev differs from the template file"),
    ("BRR050", "info", "original (not correction) row has a note for the reviewer to read"),
    ("BRR090", "error", "input error: bad JSON, missing file or column, duplicate row_id or step ID"),
]
SEVERITY = {cid: sev for cid, sev, _ in CHECKS}
CHECK_IDS = [cid for cid, _, _ in CHECKS]


class InputError(Exception):
    """An input problem (BRR090). The CLI exits 2."""


@dataclass
class EntryDef:
    entry_id: str
    label: str
    type: str
    unit: str = ""
    low: Optional[float] = None
    high: Optional[float] = None
    alert_low: Optional[float] = None
    alert_high: Optional[float] = None
    required: bool = False
    options: list = field(default_factory=list)


@dataclass
class Step:
    step_id: str
    seq: int
    name: str
    max_minutes: Optional[float]
    entries: dict  # entry_id -> EntryDef, in template order
    performed: list
    verified: list


@dataclass
class Template:
    template_id: str
    rev: str
    steps: dict  # step_id -> Step, in template order


@dataclass
class Row:
    row_id: str
    batch_id: str
    step_id: str
    entry_id: str
    value: str
    unit: str
    recorded_at: str
    user_id: str
    correction_of: str
    note: str
    t: Optional[datetime] = None  # recorded_at in UTC, or None


@dataclass
class Signature:
    batch_id: str
    step_id: str
    meaning: str
    user_id: str
    signed_at: str
    t: Optional[datetime] = None


@dataclass
class User:
    user_id: str
    display_name: str
    roles: list
    active_from: Optional[datetime]  # inclusive, UTC
    active_to: Optional[datetime]  # exclusive, UTC

    def active_at(self, t):
        if self.active_from and t < self.active_from:
            return False
        return not (self.active_to and t >= self.active_to)


@dataclass
class Batch:
    batch_id: str
    template_id: str
    template_rev: str
    started_at: str
    closed_at: str
    start_t: Optional[datetime] = None
    close_t: Optional[datetime] = None


@dataclass
class Export:
    batches: list
    rows: list
    signatures: list
    users: dict


@dataclass(frozen=True)
class Finding:
    id: str
    step_id: str = ""
    entry_id: str = ""
    row_id: str = ""
    message: str = ""

    @property
    def severity(self):
        return SEVERITY[self.id]


@dataclass
class Context:
    """Everything the checks need for one batch."""
    template: Template
    batch: Batch
    rows: list  # rows of this batch, file order
    signatures: list  # signatures of this batch
    users: dict
    all_rows: dict  # row_id -> Row, whole export

    def step_rows(self, step_id, original_only=False, timed_only=False):
        return [r for r in self.rows if r.step_id == step_id
                and not (original_only and r.correction_of)
                and not (timed_only and r.t is None)]
