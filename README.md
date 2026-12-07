# trid-timing-check

Find where a mortgage timeline breaks the TRID "know before you owe" timing rules, with both business-day calendars and every federal holiday handled.

[![Checks](https://github.com/bde-labs/trid-timing-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/trid-timing-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/trid-timing-check trid-timing-check loans.json

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/trid-timing-check
trid-timing-check loans.json

# Or clone the repository and run the module on the bundled synthetic samples
git clone https://github.com/bde-labs/trid-timing-check.git && cd trid-timing-check
python3 -B -m trid_timing_check samples/valid.json
python3 -B -m trid_timing_check --json samples/revised-le.json
bash check
```

Output of `python3 -B -m trid_timing_check samples/thanksgiving.json` (exit code 1):

```text
samples/thanksgiving.json:TR-1002 cd-waiting-period error: consummation Mon 2026-11-30 is before the third business day after Closing Disclosure CD1 was received (Fri 2026-11-27): earliest Tue 2026-12-01
files: 1, loans: 2, errors: 1
```

A small offline tool that reads a made-up mortgage timeline and lists each place it breaks the federal "know before you owe" timing rules (Truth in Lending, Regulation Z, 12 CFR 1026.19(e) and (f)). The input is a JSON file with the application date, the lender's open days, when each Loan Estimate and Closing Disclosure was handed over, mailed or emailed, and the closing date. Each finding names the loan and gives a plain reason with weekdays. It only reads the files you name: no network, nothing is written or fixed.

**This is an engineering demo on made-up data. It is not legal advice and not a compliance review. A clean run does not mean a loan complies.** Every loan and date in the samples is invented. The consummation date is an input, because state law decides when consummation happens. Whether an APR became inaccurate (or the product or a prepayment penalty changed) is an input, `new_wait_reason`, not computed. E-Sign consent, who may deliver the disclosures and the bona fide financial emergency are not judged: a waiver only turns an error into an `info` line.

## Run

```
python3 -B -m trid_timing_check [--json] FILE...
bash check
```

Each file is JSON `{"loans": [ ... ]}`. A loan has `loan_id`, `application_date`, `consummation_date`, optional `timeshare` (true or false), `creditor_calendar` (`open_weekdays` as names from Mon to Sun and `closed_dates`), `loan_estimates`, `closing_disclosures` and `waivers` (`le_7_day`, `cd_3_day`). Dates are written YYYY-MM-DD and must lie from 2022-01-01 to 2035-12-31. A disclosure has an `id`, a `kind`, a `provided_date`, a `method` (`in_person`, `mail`, `email` or null) and a `received_date` (or null). A revised Loan Estimate also has a `trigger_date`, the day the creditor got enough information to give a reason for the revision. A Closing Disclosure also has a `new_wait_reason` (null, `apr`, `product` or `prepayment_penalty`).

Output is one line per finding, `<file>:<loan_id> <check-id> <severity>: <message>`, then `files: F, loans: L, errors: E`. With `--json` it prints one object with `summary` and `findings`. Exit 1 if any finding is an `error`, 0 otherwise. Exit 2, with nothing on stdout and one stderr line, for an unreadable or invalid file, a usage error, a missing key, a bad date or weekday name, a `received_date` before its `provided_date`, or any date outside the range.

## The two calendars

The rule uses two different calendars. Mixing them up flags good files or lets a closing happen too early.

- **Specific business day** (12 CFR 1026.2(a)(6), comment 2(a)(6)-2): every day except Sundays and the federal holidays of 5 U.S.C. 6103(a), on their **actual** dates: Jan 1; 3rd Monday of Jan; 3rd Monday of Feb; last Monday of May; Jun 19; Jul 4; 1st Monday of Sep; 2nd Monday of Oct; Nov 11; 4th Thursday of Nov; Dec 25. Saturdays count. A weekday that is only the observed holiday (for example Fri 2026-07-03) is a business day. It is used for the 7 days before consummation, the 4 days after a revised Loan Estimate, the 3 days after a Closing Disclosure and the 3 days for mail or email to be presumed received.
- **General business day** (1026.2(a)(6), comment 2(a)(6)-1): a day on which the creditor's offices are open for substantially all business functions. Here, a weekday in `open_weekdays` that is not in `closed_dates`. It is used only for the 3 days to send the Loan Estimate after the application and the 3 days to send a revised one after the trigger.

`add(d, n)` is the n-th business day after d; d itself is not counted. In Thanksgiving week 2026 the two calendars give different deadlines for the same application.

## Receipt

The receipt of a disclosure is its `received_date` when given and not later than the presumption. Otherwise it is the `provided_date` for `in_person`, or the 3rd specific business day after the `provided_date` for mail or email (a blank method is treated as mail). When a `received_date` is later than the presumption, the tool uses the presumption and prints an `info` line; the rule text does not say which controls. There is one receipt per disclosure; several consumers with different receipt dates are out of scope.

## Checks

- `le-delivery`: an `error` when there is no initial Loan Estimate, or it was provided after the 3rd general business day after the application.
- `le-waiting-period`: skipped for timeshares. An `error` when consummation is before the 7th specific business day after the initial Loan Estimate was provided (counted from delivery or mailing, not receipt). With the `le_7_day` waiver it is an `info`.
- `le-revision`: for each revised Loan Estimate, an `error` when it was provided after the 3rd general business day after its trigger date, when it was provided on or after the date of the earliest Closing Disclosure, or when consummation is before the 4th specific business day after its receipt.
- `cd-waiting-period`: an `error` when there is no initial Closing Disclosure (timeshares included). Otherwise, unless the loan is a timeshare, an `error` when consummation is before the 3rd specific business day after the receipt of the initial Closing Disclosure and of each corrected one that has a `new_wait_reason`. With the `cd_3_day` waiver it is an `info`. A corrected one with no reason is an `error` only when it was received after consummation.

Not covered: fee tolerances, APR accuracy, the rescission period after closing, reverse mortgages, HELOCs, the 30-day corrected Closing Disclosure after consummation, state rules, and generating or fixing disclosures.

## Contributing

Bug reports and ideas are welcome. Open an issue at https://github.com/bde-labs/trid-timing-check/issues or start a thread at https://github.com/bde-labs/trid-timing-check/discussions. Run `bash check` before you send a pull request.
