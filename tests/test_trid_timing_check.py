import io
import json
import os
import unittest
from datetime import date
from typing import Any, Dict, List, Optional, Tuple, Union

from trid_timing_check.cli import main
from trid_timing_check.days import add_days, holidays
from trid_timing_check.model import Calendar

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")
NL = chr(10)
Doc = Dict[str, Any]
FIVE = Calendar((0, 1, 2, 3, 4), ())
SIX = Calendar((0, 1, 2, 3, 4, 5), ())


def iso(text: str) -> date:
    return date(int(text[0:4]), int(text[5:7]), int(text[8:10]))


def estimate(eid: str, kind: str, provided: str, method: Optional[str], trigger: Optional[str] = None, received: Optional[str] = None) -> Doc:
    found: Doc = {"id": eid, "kind": kind, "provided_date": provided, "method": method, "received_date": received}
    if trigger is not None:
        found["trigger_date"] = trigger
    return found


def closing(cid: str, kind: str, provided: str, method: Optional[str], reason: Optional[str] = None, received: Optional[str] = None) -> Doc:
    return {"id": cid, "kind": kind, "provided_date": provided, "method": method, "received_date": received, "new_wait_reason": reason}


def loan(**changes: Any) -> Doc:
    base: Doc = {"loan_id": "TR-1", "application_date": "2026-10-05", "consummation_date": "2026-11-10",
                 "creditor_calendar": {"open_weekdays": ["Mon", "Tue", "Wed", "Thu", "Fri"], "closed_dates": []},
                 "loan_estimates": [estimate("LE1", "initial", "2026-10-08", "email"), estimate("LE2", "revised", "2026-10-21", "in_person", "2026-10-19")],
                 "closing_disclosures": [closing("CD1", "initial", "2026-11-02", "email")], "waivers": {"le_7_day": False, "cd_3_day": False}}
    base.update(changes)
    return base


def run(source: Union[Doc, str, bytes], *flags: str) -> Tuple[int, str, str]:
    if isinstance(source, dict):
        source = json.dumps({"loans": [source]})
    data = source if isinstance(source, bytes) else source.encode("utf-8")
    out, err = io.StringIO(), io.StringIO()
    code = main(list(flags) + ["t.json"], out, err, lambda path: data)
    return code, out.getvalue(), err.getvalue()


def has(out: str, check: str, severity: str, fragment: str = "") -> bool:
    prefix = "t.json:TR-1 %s %s: " % (check, severity)
    return any(row.startswith(prefix) and fragment in row for row in out.split(NL))


def count(out: str, check: str, severity: Optional[str] = None) -> int:
    return sum(1 for row in out.split(NL) if row.startswith("t.json:TR-1 %s " % check) and (severity is None or (" %s: " % severity) in row))


def sample(name: str) -> Tuple[int, str]:
    out, err = io.StringIO(), io.StringIO()
    code = main([os.path.join(SAMPLES, name)], out, err)
    return code, out.getvalue().replace(SAMPLES + os.sep, "")


class TridTimingCheckTests(unittest.TestCase):
    def assert_exit2(self, source: Union[Doc, str, bytes], fragment: str) -> None:
        code, out, err = run(source)
        self.assertEqual((code, out), (2, ""), out)
        self.assertTrue(err.startswith("error: t.json: ") and fragment in err and err.count(NL) == 1, err)

    def assert_add(self, start: str, count_days: int, specific: bool, calendar: Calendar, want: str) -> None:
        self.assertEqual(add_days(iso(start), count_days, specific, calendar).isoformat(), want, start)

    def test_valid_sample_exits_0_with_no_findings(self) -> None:
        self.assertEqual(sample("valid.json"), (0, "files: 1, loans: 1, errors: 0" + NL))

    def test_thanksgiving_sample_exits_1_with_one_error_on_the_first_loan(self) -> None:
        code, out = sample("thanksgiving.json")
        self.assertEqual(code, 1)
        self.assertEqual(out.count(" error: "), 1, out)
        self.assertIn("thanksgiving.json:TR-1002 cd-waiting-period error: ", out)
        self.assertIn("(Fri 2026-11-27): earliest Tue 2026-12-01", out)

    def test_revised_le_sample_exits_1_with_three_revision_errors(self) -> None:
        code, out = sample("revised-le.json")
        self.assertEqual(code, 1)
        self.assertEqual(out.count("le-revision error: "), 3, out)
        self.assertIn("on or after the Closing Disclosure date", out)

    def test_cd_short_sample_exits_1(self) -> None:
        code, out = sample("cd-short.json")
        self.assertEqual(code, 1)
        self.assertTrue(out.strip().endswith("loans: 2, errors: 2"), out)

    def test_specific_calendar_seven_days_from_a_monday(self) -> None:
        self.assert_add("2026-06-01", 7, True, FIVE, "2026-06-09")

    def test_specific_calendar_skips_thanksgiving(self) -> None:
        self.assert_add("2026-11-20", 7, True, FIVE, "2026-11-30")

    def test_specific_calendar_in_person_cd_before_an_observed_holiday(self) -> None:
        self.assert_add("2026-07-01", 3, True, FIVE, "2026-07-06")

    def test_specific_calendar_mailed_cd(self) -> None:
        self.assert_add("2026-06-04", 3, True, FIVE, "2026-06-08")
        self.assert_add("2026-06-08", 3, True, FIVE, "2026-06-11")

    def test_specific_calendar_four_days_after_a_revised_estimate(self) -> None:
        self.assert_add("2026-07-03", 4, True, FIVE, "2026-07-09")

    def test_specific_calendar_juneteenth_on_a_friday(self) -> None:
        self.assert_add("2026-06-16", 3, True, FIVE, "2026-06-20")

    def test_specific_calendar_across_new_year_2028(self) -> None:
        self.assert_add("2027-12-31", 3, True, FIVE, "2028-01-05")

    def test_specific_calendar_skips_columbus_day(self) -> None:
        self.assert_add("2026-10-08", 7, True, FIVE, "2026-10-17")

    def test_general_calendar_with_a_closed_christmas(self) -> None:
        self.assert_add("2026-12-23", 3, False, Calendar((0, 1, 2, 3, 4), (iso("2026-12-25"),)), "2026-12-29")

    def test_general_calendar_open_saturdays_versus_not(self) -> None:
        self.assert_add("2026-11-19", 3, False, SIX, "2026-11-23")
        self.assert_add("2026-11-19", 3, False, FIVE, "2026-11-24")

    def test_holidays_of_2026(self) -> None:
        self.assertEqual([d.isoformat() for d in holidays(2026)], ["2026-01-01", "2026-01-19", "2026-02-16", "2026-05-25", "2026-06-19", "2026-07-04",
                                                                    "2026-09-07", "2026-10-12", "2026-11-11", "2026-11-26", "2026-12-25"])

    def test_holidays_of_2027(self) -> None:
        self.assertEqual([d.isoformat() for d in holidays(2027)], ["2027-01-01", "2027-01-18", "2027-02-15", "2027-05-31", "2027-06-19", "2027-07-04",
                                                                    "2027-09-06", "2027-10-11", "2027-11-11", "2027-11-25", "2027-12-25"])

    def test_loan_estimate_on_the_third_general_business_day_passes(self) -> None:
        code, out, _ = run(loan())
        self.assertEqual((code, count(out, "le-delivery")), (0, 0), out)

    def test_loan_estimate_one_day_late_is_an_error(self) -> None:
        code, out, _ = run(loan(loan_estimates=[estimate("LE1", "initial", "2026-10-09", "email")]))
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "le-delivery", "error", "was provided Fri 2026-10-09, after the third business day of the creditor's calendar, Thu 2026-10-08 (application Mon 2026-10-05)"), out)

    def test_missing_initial_loan_estimate_is_an_error(self) -> None:
        code, out, _ = run(loan(loan_estimates=[]))
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "le-delivery", "error", "no initial Loan Estimate"), out)
        self.assertEqual(count(out, "le-waiting-period"), 0, out)

    def test_loan_estimate_uses_the_creditor_calendar_not_the_specific_one(self) -> None:
        both = loan(application_date="2026-11-23", consummation_date="2026-12-08", loan_estimates=[estimate("LE1", "initial", "2026-11-30", "mail")],
                    closing_disclosures=[closing("CD1", "initial", "2026-12-03", "in_person")],
                    creditor_calendar={"open_weekdays": ["Mon", "Tue", "Wed", "Thu", "Fri"], "closed_dates": ["2026-11-26", "2026-11-27"]})
        code, out, _ = run(both)
        self.assertEqual((code, count(out, "le-delivery")), (0, 0), out)

    def test_consummation_on_the_seventh_business_day_passes(self) -> None:
        code, out, _ = run(loan(consummation_date="2026-10-17", closing_disclosures=[closing("CD1", "initial", "2026-10-09", "in_person")], loan_estimates=[estimate("LE1", "initial", "2026-10-08", "email")]))
        self.assertEqual((code, count(out, "le-waiting-period")), (0, 0), out)

    def test_consummation_one_day_early_is_a_waiting_period_error(self) -> None:
        code, out, _ = run(loan(consummation_date="2026-10-16", closing_disclosures=[closing("CD1", "initial", "2026-10-09", "in_person")], loan_estimates=[estimate("LE1", "initial", "2026-10-08", "email")]))
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "le-waiting-period", "error", "earliest Sat 2026-10-17"), out)

    def test_seven_day_waiver_turns_the_error_into_info(self) -> None:
        code, out, _ = run(loan(consummation_date="2026-10-16", loan_estimates=[estimate("LE1", "initial", "2026-10-08", "email")], closing_disclosures=[closing("CD1", "initial", "2026-10-09", "in_person")],
                                waivers={"le_7_day": True, "cd_3_day": False}))
        self.assertEqual(code, 0, out)
        self.assertTrue(has(out, "le-waiting-period", "info", "waiver present, the bona fide emergency is not judged"), out)

    def test_timeshare_skips_the_seven_day_wait(self) -> None:
        code, out, _ = run(loan(timeshare=True, consummation_date="2026-10-16", loan_estimates=[estimate("LE1", "initial", "2026-10-08", "email")], closing_disclosures=[closing("CD1", "initial", "2026-10-09", "in_person")]))
        self.assertEqual((code, count(out, "le-waiting-period")), (0, 0), out)

    def test_timeshare_still_needs_an_initial_closing_disclosure(self) -> None:
        code, out, _ = run(loan(timeshare=True, closing_disclosures=[]))
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "cd-waiting-period", "error", "no initial Closing Disclosure"), out)

    def test_timeshare_skips_the_closing_disclosure_wait(self) -> None:
        code, out, _ = run(loan(timeshare=True, consummation_date="2026-11-03"))
        self.assertEqual((code, count(out, "cd-waiting-period")), (0, 0), out)

    def test_revised_estimate_mailed_too_close_to_consummation_is_an_error(self) -> None:
        code, out, _ = run(loan(consummation_date="2026-11-23", loan_estimates=[estimate("LE1", "initial", "2026-10-08", "email"), estimate("LE2", "revised", "2026-11-16", "mail", "2026-11-13")],
                                closing_disclosures=[closing("CD1", "initial", "2026-11-17", "in_person")]))
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "le-revision", "error", "earliest Tue 2026-11-24"), out)

    def test_revised_estimate_on_the_closing_disclosure_date_is_an_error(self) -> None:
        code, out, _ = run(loan(loan_estimates=[estimate("LE1", "initial", "2026-10-08", "email"), estimate("LE2", "revised", "2026-11-02", "in_person", "2026-10-30")]))
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "le-revision", "error", "on or after the Closing Disclosure date Mon 2026-11-02"), out)

    def test_revised_estimate_after_the_third_business_day_of_its_trigger_is_an_error(self) -> None:
        code, out, _ = run(loan(loan_estimates=[estimate("LE1", "initial", "2026-10-08", "email"), estimate("LE2", "revised", "2026-10-23", "in_person", "2026-10-19")]))
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "le-revision", "error", "after the third business day of the creditor's calendar, Thu 2026-10-22 (trigger Mon 2026-10-19)"), out)

    def test_revised_estimate_on_the_third_business_day_passes(self) -> None:
        self.assertEqual(count(run(loan(loan_estimates=[estimate("LE1", "initial", "2026-10-08", "email"), estimate("LE2", "revised", "2026-10-22", "in_person", "2026-10-19")]))[1], "le-revision"), 0)

    def test_initial_closing_disclosure_received_too_late_for_consummation_is_an_error(self) -> None:
        code, out, _ = run(loan(application_date="2026-10-05", consummation_date="2026-11-30", closing_disclosures=[closing("CD1", "initial", "2026-11-23", "email")]))
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "cd-waiting-period", "error", "(Fri 2026-11-27): earliest Tue 2026-12-01"), out)

    def test_emailed_closing_disclosure_with_same_day_receipt_passes_three_days_later(self) -> None:
        code, out, _ = run(loan(consummation_date="2026-11-06", closing_disclosures=[closing("CD1", "initial", "2026-11-02", "email", received="2026-11-02")]))
        self.assertEqual((code, count(out, "cd-waiting-period")), (0, 0), out)

    def test_receipt_later_than_the_presumption_prints_info_and_uses_the_presumption(self) -> None:
        code, out, _ = run(loan(closing_disclosures=[closing("CD1", "initial", "2026-11-02", "email", received="2026-11-09")]))
        self.assertEqual(code, 0, out)
        self.assertTrue(has(out, "cd-waiting-period", "info", "received_date Mon 2026-11-09 is later than the presumption Thu 2026-11-05; the presumption is used"), out)

    def test_blank_method_is_treated_as_mail(self) -> None:
        code, out, _ = run(loan(consummation_date="2026-11-06", closing_disclosures=[closing("CD1", "initial", "2026-11-02", None)]))
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "cd-waiting-period", "error", "(Thu 2026-11-05): earliest Mon 2026-11-09"), out)

    def test_three_day_waiver_turns_the_error_into_info(self) -> None:
        code, out, _ = run(loan(consummation_date="2026-11-06", waivers={"le_7_day": False, "cd_3_day": True}))
        self.assertEqual(code, 0, out)
        self.assertTrue(has(out, "cd-waiting-period", "info", "waiver present"), out)

    def test_corrected_closing_disclosure_with_a_reason_needs_three_days(self) -> None:
        code, out, _ = run(loan(consummation_date="2026-11-07", closing_disclosures=[closing("CD1", "initial", "2026-10-30", "in_person"), closing("CD2", "corrected", "2026-11-06", "in_person", "apr")]))
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "cd-waiting-period", "error", "Closing Disclosure CD2 was received (Fri 2026-11-06): earliest Tue 2026-11-10"), out)

    def test_corrected_closing_disclosure_with_no_reason_passes(self) -> None:
        code, out, _ = run(loan(consummation_date="2026-11-07", closing_disclosures=[closing("CD1", "initial", "2026-10-30", "in_person"), closing("CD2", "corrected", "2026-11-06", "in_person")]))
        self.assertEqual((code, count(out, "cd-waiting-period")), (0, 0), out)

    def test_corrected_closing_disclosure_with_no_reason_received_after_consummation_is_an_error(self) -> None:
        code, out, _ = run(loan(consummation_date="2026-11-07", closing_disclosures=[closing("CD1", "initial", "2026-10-30", "in_person"), closing("CD2", "corrected", "2026-11-09", "in_person")]))
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "cd-waiting-period", "error", "was received Mon 2026-11-09, after consummation Sat 2026-11-07"), out)

    def test_missing_initial_closing_disclosure_is_an_error(self) -> None:
        code, out, _ = run(loan(closing_disclosures=[closing("CD2", "corrected", "2026-11-02", "in_person")]))
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "cd-waiting-period", "error", "no initial Closing Disclosure"), out)

    def test_invalid_json_exits_2(self) -> None:
        self.assert_exit2("{not json", "not valid JSON")

    def test_nan_exits_2(self) -> None:
        self.assert_exit2('{"loans": NaN}', "not valid JSON")

    def test_very_deep_nesting_exits_2(self) -> None:
        self.assert_exit2("[" * 200000, "not valid JSON")

    def test_missing_consummation_date_exits_2(self) -> None:
        bad = loan()
        del bad["consummation_date"]
        self.assert_exit2(bad, "loans[0]: missing key 'consummation_date'")

    def test_received_date_before_provided_date_exits_2(self) -> None:
        self.assert_exit2(loan(closing_disclosures=[closing("CD1", "initial", "2026-11-02", "email", received="2026-11-01")]), "received_date: is before provided_date")

    def test_unknown_weekday_name_exits_2(self) -> None:
        self.assert_exit2(loan(creditor_calendar={"open_weekdays": ["Mon", "Funday"], "closed_dates": []}), "open_weekdays: expected one of Mon, Tue, Wed, Thu, Fri, Sat, Sun")

    def test_empty_open_weekdays_exits_2(self) -> None:
        self.assert_exit2(loan(creditor_calendar={"open_weekdays": [], "closed_dates": []}), "open_weekdays must be a list with at least one weekday")

    def test_date_in_2021_exits_2(self) -> None:
        self.assert_exit2(loan(application_date="2021-12-31"), "application_date: not a date written as YYYY-MM-DD from 2022-01-01 to 2035-12-31")

    def test_business_day_after_2035_exits_2(self) -> None:
        self.assert_exit2(loan(application_date="2035-12-29", consummation_date="2035-12-31", loan_estimates=[estimate("LE1", "initial", "2035-12-29", "in_person")], closing_disclosures=[closing("CD1", "initial", "2035-12-29", "in_person")]),
                          "TR-1: a business day after Sat 2035-12-29 falls after 2035-12-31")

    def test_date_not_written_as_iso_exits_2(self) -> None:
        self.assert_exit2(loan(application_date="20261005"), "application_date: not a date")

    def test_impossible_date_exits_2(self) -> None:
        self.assert_exit2(loan(application_date="2026-02-30"), "application_date: not a date")

    def test_unknown_method_exits_2(self) -> None:
        self.assert_exit2(loan(closing_disclosures=[closing("CD1", "initial", "2026-11-02", "pigeon")]), "method: expected one of in_person, mail, email")

    def test_unknown_wait_reason_exits_2(self) -> None:
        self.assert_exit2(loan(closing_disclosures=[closing("CD1", "initial", "2026-11-02", "email", "color")]), "new_wait_reason: expected one of")

    def test_revised_estimate_without_a_trigger_date_exits_2(self) -> None:
        self.assert_exit2(loan(loan_estimates=[estimate("LE1", "initial", "2026-10-08", "email"), estimate("LE2", "revised", "2026-10-21", "in_person")]), "missing key 'trigger_date'")

    def test_unknown_estimate_kind_exits_2(self) -> None:
        self.assert_exit2(loan(loan_estimates=[estimate("LE1", "third", "2026-10-08", "email")]), "kind: expected one of initial, revised")

    def test_loan_id_with_a_space_exits_2(self) -> None:
        self.assert_exit2(loan(loan_id="TR 1"), "loan_id: expected a short word")

    def test_waiver_that_is_not_true_or_false_exits_2(self) -> None:
        self.assert_exit2(loan(waivers={"le_7_day": "yes", "cd_3_day": False}), "le_7_day: expected true or false")

    def test_timeshare_that_is_not_true_or_false_exits_2(self) -> None:
        self.assert_exit2(loan(timeshare="no"), "timeshare: expected true or false")

    def test_empty_loans_list_exits_2(self) -> None:
        self.assert_exit2('{"loans": []}', "at least one loan")

    def test_empty_file_exits_2(self) -> None:
        self.assert_exit2("  ", "the file is empty")

    def test_invalid_utf8_exits_2(self) -> None:
        self.assert_exit2(b"{" + bytes([255]) + b"}", "not valid UTF-8")

    def test_unreadable_file_exits_2(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        code = main(["no-such-file.json"], out, err)
        self.assertEqual((code, out.getvalue(), err.getvalue()), (2, "", "error: no-such-file.json: cannot read the file" + NL))

    def test_usage_errors_exit_2_with_one_stderr_line(self) -> None:
        for argv in ([], ["--json"], ["--nope", "a.json"], ["--json", "--json", "a.json"]):
            out, err = io.StringIO(), io.StringIO()
            code = main(argv, out, err, lambda path: b"")
            self.assertEqual((code, out.getvalue(), err.getvalue()), (2, "", "error: expected [--json] FILE..." + NL), argv)

    def test_json_output_has_summary_and_findings(self) -> None:
        code, out, _ = run(loan(loan_estimates=[]), "--json")
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(sorted(data), ["findings", "summary"])
        self.assertEqual(data["summary"], "files: 1, loans: 1, errors: 1")
        self.assertEqual(sorted(data["findings"][0]), ["check", "file", "loan_id", "message", "severity"])

    def test_two_files_are_both_counted_and_a_bad_second_file_exits_2(self) -> None:
        good = json.dumps({"loans": [loan(), loan(loan_id="TR-2")]}).encode("utf-8")
        files: Dict[str, bytes] = {"a.json": good, "b.json": good, "c.json": b"[]"}
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(main(["a.json", "b.json"], out, err, lambda path: files[path]), 0)
        self.assertEqual(out.getvalue().strip(), "files: 2, loans: 4, errors: 0")
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(main(["a.json", "c.json"], out, err, lambda path: files[path]), 2)
        self.assertEqual((out.getvalue(), err.getvalue()), ("", "error: c.json: the file: expected an object" + NL))


if __name__ == "__main__":
    unittest.main()
