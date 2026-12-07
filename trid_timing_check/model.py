from datetime import date
from typing import List, NamedTuple, Optional, Tuple

MAX_FILE_BYTES = 1000000
FIRST_DAY = date(2022, 1, 1)
LAST_DAY = date(2035, 12, 31)
DIGITS = "0123456789"
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
METHODS = ("in_person", "mail", "email")
REASONS = ("apr", "product", "prepayment_penalty")


class InputError(Exception):
    """The run exits 2 with one stderr line."""


class Finding(NamedTuple):
    file: str
    loan_id: str
    check: str
    severity: str
    message: str


class Calendar(NamedTuple):
    open_weekdays: Tuple[int, ...]
    closed: Tuple[date, ...]


class Disclosure(NamedTuple):
    did: str
    kind: str
    provided: date
    method: Optional[str]
    received: Optional[date]
    trigger: Optional[date]
    reason: Optional[str]


class Loan(NamedTuple):
    loan_id: str
    application: date
    consummation: date
    timeshare: bool
    calendar: Calendar
    estimates: List[Disclosure]
    closings: List[Disclosure]
    le_waiver: bool
    cd_waiver: bool


def parse_date(text: object) -> Optional[date]:
    """An ISO date written exactly as YYYY-MM-DD, or None. Python versions differ on other spellings, so only this one is read."""
    if not isinstance(text, str) or len(text) != 10 or text[4] != "-" or text[7] != "-":
        return None
    parts = (text[0:4], text[5:7], text[8:10])
    if not all(c in DIGITS for part in parts for c in part):
        return None
    try:
        return date(int(parts[0]), int(parts[1]), int(parts[2]))
    except ValueError:
        return None


def is_word(value: object) -> bool:
    """A non-empty printable string with no space, safe to print on one output line."""
    return isinstance(value, str) and value != "" and value.isprintable() and " " not in value and len(value) <= 64


def shown(day: date) -> str:
    return "%s %s" % (WEEKDAYS[day.weekday()], day.isoformat())
