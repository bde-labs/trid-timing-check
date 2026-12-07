import json
from datetime import date
from typing import Any, Dict, List, Optional

from .model import (FIRST_DAY, LAST_DAY, METHODS, REASONS, WEEKDAYS, Calendar, Disclosure, InputError, Loan, is_word, parse_date)

LOAN_KEYS = ("loan_id", "application_date", "consummation_date", "creditor_calendar", "loan_estimates", "closing_disclosures", "waivers")
ESTIMATE_KEYS = ("id", "kind", "provided_date", "method", "received_date")
CLOSING_KEYS = ("id", "kind", "provided_date", "method", "received_date", "new_wait_reason")


def need(obj: Any, keys: Any, where: str) -> Dict[str, Any]:
    if not isinstance(obj, dict):
        raise InputError("%s: expected an object" % where)
    for key in keys:
        if key not in obj:
            raise InputError("%s: missing key '%s'" % (where, key))
    return obj


def need_date(value: Any, where: str, nullable: bool = False) -> Any:
    if value is None and nullable:
        return None
    found = parse_date(value)
    if found is None or not FIRST_DAY <= found <= LAST_DAY:
        raise InputError("%s: not a date written as YYYY-MM-DD from %s to %s" % (where, FIRST_DAY.isoformat(), LAST_DAY.isoformat()))
    return found


def need_bool(value: Any, where: str) -> bool:
    if not isinstance(value, bool):
        raise InputError("%s: expected true or false" % where)
    return value


def need_choice(value: Any, choices: Any, where: str, nullable: bool = False) -> Optional[str]:
    if value is None and nullable:
        return None
    if not isinstance(value, str) or value not in choices:
        raise InputError("%s: expected one of %s" % (where, ", ".join(choices)))
    return value


def load_calendar(raw: Any, where: str) -> Calendar:
    obj = need(raw, ("open_weekdays", "closed_dates"), where)
    if not isinstance(obj["open_weekdays"], list) or not obj["open_weekdays"] or not isinstance(obj["closed_dates"], list):
        raise InputError("%s: open_weekdays must be a list with at least one weekday and closed_dates a list" % where)
    names = [need_choice(n, WEEKDAYS, "%s.open_weekdays" % where) for n in obj["open_weekdays"]]
    closed = [need_date(d, "%s.closed_dates" % where) for d in obj["closed_dates"]]
    return Calendar(tuple(sorted(set(WEEKDAYS.index(str(n)) for n in names))), tuple(closed))


def load_disclosure(index: int, raw: Any, where: str, keys: Any, kinds: Any, estimate: bool) -> Disclosure:
    where = "%s[%d]" % (where, index)
    obj = need(raw, keys, where)
    if not is_word(obj["id"]):
        raise InputError("%s.id: expected a short word with no spaces" % where)
    kind = str(need_choice(obj["kind"], kinds, where + ".kind"))
    provided = need_date(obj["provided_date"], where + ".provided_date")
    received = need_date(obj["received_date"], where + ".received_date", True)
    if received is not None and received < provided:
        raise InputError("%s.received_date: is before provided_date" % where)
    trigger: Optional[date] = None
    reason: Optional[str] = None
    if estimate and kind == "revised":
        trigger = need_date(need(obj, ("trigger_date",), where)["trigger_date"], where + ".trigger_date")
    if not estimate:
        reason = need_choice(obj["new_wait_reason"], REASONS, where + ".new_wait_reason", True)
    return Disclosure(obj["id"], kind, provided, need_choice(obj["method"], METHODS, where + ".method", True), received, trigger, reason)


def load_loan(index: int, raw: Any) -> Loan:
    where = "loans[%d]" % index
    obj = need(raw, LOAN_KEYS, where)
    if not is_word(obj["loan_id"]):
        raise InputError("%s.loan_id: expected a short word with no spaces" % where)
    timeshare = need_bool(obj.get("timeshare", False), where + ".timeshare")
    for key in ("loan_estimates", "closing_disclosures"):
        if not isinstance(obj[key], list):
            raise InputError("%s.%s: expected a list" % (where, key))
    waivers = need(obj["waivers"], ("le_7_day", "cd_3_day"), where + ".waivers")
    return Loan(obj["loan_id"], need_date(obj["application_date"], where + ".application_date"), need_date(obj["consummation_date"], where + ".consummation_date"), timeshare,
                load_calendar(obj["creditor_calendar"], where + ".creditor_calendar"),
                [load_disclosure(i, e, where + ".loan_estimates", ESTIMATE_KEYS, ("initial", "revised"), True) for i, e in enumerate(obj["loan_estimates"])],
                [load_disclosure(i, c, where + ".closing_disclosures", CLOSING_KEYS, ("initial", "corrected"), False) for i, c in enumerate(obj["closing_disclosures"])],
                need_bool(waivers["le_7_day"], where + ".waivers.le_7_day"), need_bool(waivers["cd_3_day"], where + ".waivers.cd_3_day"))


def reject_constant(name: str) -> Any:
    raise ValueError(name)


def load_loans(text: str) -> List[Loan]:
    """Parse one file's text. Anything that is not the documented shape raises InputError."""
    try:
        doc = json.loads(text, parse_constant=reject_constant)
    except (ValueError, RecursionError):
        raise InputError("not valid JSON")
    obj = need(doc, ("loans",), "the file")
    if not isinstance(obj["loans"], list) or not obj["loans"]:
        raise InputError("loans: expected a list with at least one loan")
    return [load_loan(i, loan) for i, loan in enumerate(obj["loans"])]
