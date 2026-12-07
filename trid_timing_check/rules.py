from datetime import date
from typing import List, Optional, Tuple

from .days import add_days
from .model import Disclosure, InputError, Loan, shown

Row = Tuple[str, str, str]


def presumed(d: Disclosure, loan: Loan) -> date:
    """In person: the day it was provided. Otherwise (mail, email or blank): the third specific business day after it was sent."""
    return d.provided if d.method == "in_person" else add_days(d.provided, 3, True, loan.calendar)


def receipt(d: Disclosure, loan: Loan, check: str, rows: List[Row]) -> date:
    """The received_date when it is not later than the presumption, otherwise the presumption (with an info line when the evidence was later)."""
    assumed = presumed(d, loan)
    if d.received is not None and d.received <= assumed:
        return d.received
    if d.received is not None:
        rows.append((check, "info", "%s: received_date %s is later than the presumption %s; the presumption is used" % (d.did, shown(d.received), shown(assumed))))
    return assumed


def delivery_rows(loan: Loan, initial: Optional[Disclosure]) -> List[Row]:
    if initial is None:
        return [("le-delivery", "error", "no initial Loan Estimate")]
    deadline = add_days(loan.application, 3, False, loan.calendar)
    if initial.provided > deadline:
        return [("le-delivery", "error", "initial Loan Estimate %s was provided %s, after the third business day of the creditor's calendar, %s (application %s)" % (
            initial.did, shown(initial.provided), shown(deadline), shown(loan.application)))]
    return []


def waiting_rows(loan: Loan, initial: Optional[Disclosure]) -> List[Row]:
    if loan.timeshare or initial is None:
        return []
    earliest = add_days(initial.provided, 7, True, loan.calendar)
    if loan.consummation >= earliest:
        return []
    text = "consummation %s is before the seventh business day after the initial Loan Estimate %s was provided (%s): earliest %s" % (
        shown(loan.consummation), initial.did, shown(initial.provided), shown(earliest))
    if loan.le_waiver:
        return [("le-waiting-period", "info", "%s; waiver present, the bona fide emergency is not judged" % text)]
    return [("le-waiting-period", "error", text)]


def revision_rows(loan: Loan) -> List[Row]:
    rows: List[Row] = []
    first_cd = min((c.provided for c in loan.closings), default=None)
    for e in loan.estimates:
        if e.kind != "revised" or e.trigger is None:
            continue
        deadline = add_days(e.trigger, 3, False, loan.calendar)
        if e.provided > deadline:
            rows.append(("le-revision", "error", "revised Loan Estimate %s was provided %s, after the third business day of the creditor's calendar, %s (trigger %s)" % (
                e.did, shown(e.provided), shown(deadline), shown(e.trigger))))
        if first_cd is not None and e.provided >= first_cd:
            rows.append(("le-revision", "error", "revised Loan Estimate %s was provided %s, on or after the Closing Disclosure date %s" % (e.did, shown(e.provided), shown(first_cd))))
        got = receipt(e, loan, "le-revision", rows)
        earliest = add_days(got, 4, True, loan.calendar)
        if loan.consummation < earliest:
            rows.append(("le-revision", "error", "consummation %s is before the fourth business day after revised Loan Estimate %s was received (%s): earliest %s" % (
                shown(loan.consummation), e.did, shown(got), shown(earliest))))
    return rows


def closing_rows(loan: Loan) -> List[Row]:
    rows: List[Row] = []
    if not any(c.kind == "initial" for c in loan.closings):
        rows.append(("cd-waiting-period", "error", "no initial Closing Disclosure"))
    if loan.timeshare:
        return rows
    for c in loan.closings:
        if c.kind == "corrected" and c.reason is None:
            got = receipt(c, loan, "cd-waiting-period", rows)
            if got > loan.consummation:
                rows.append(("cd-waiting-period", "error", "corrected Closing Disclosure %s was received %s, after consummation %s" % (c.did, shown(got), shown(loan.consummation))))
            continue
        got = receipt(c, loan, "cd-waiting-period", rows)
        earliest = add_days(got, 3, True, loan.calendar)
        if loan.consummation >= earliest:
            continue
        text = "consummation %s is before the third business day after Closing Disclosure %s was received (%s): earliest %s" % (shown(loan.consummation), c.did, shown(got), shown(earliest))
        if loan.cd_waiver:
            rows.append(("cd-waiting-period", "info", "%s; waiver present, the bona fide emergency is not judged" % text))
        else:
            rows.append(("cd-waiting-period", "error", text))
    return rows


def check_loan(loan: Loan) -> List[Row]:
    initial = min((e for e in loan.estimates if e.kind == "initial"), key=lambda e: e.provided, default=None)
    try:
        return delivery_rows(loan, initial) + waiting_rows(loan, initial) + revision_rows(loan) + closing_rows(loan)
    except InputError as problem:
        raise InputError("%s: %s" % (loan.loan_id, problem))
