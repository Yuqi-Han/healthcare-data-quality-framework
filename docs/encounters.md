# Healthcare Data Quality Framework

**Can a batch of encounter records be released for analytics?** This portfolio demo checks a synthetic patient registry and encounter feed in SQLite. Python exports an exception queue, rule counts and a standalone HTML dashboard. The demo holds the batch if any row fails a check.

[SQL rules](../sql/checks.sql) · [Validation engine](../encounters.py) · [Tests](../test_quality.py) · [Example findings](../reports/demo/exceptions.csv)

## Run locally

Use Python 3.10+ with SQLite window functions. No packages, database server or credentials are required. From the project root run:

```sh
python encounters.py
python encounters.py --clean --strict
python -m unittest -v
```

On Windows, replace `python` with `py` if needed. Open `reports/demo/dashboard.html` or `reports/clean/dashboard.html` in a browser after extracting the archive. Each run overwrites its own output folder's generated files. The generator is deterministic. Editing the output CSV files will not change the input.

## Results

| Fixture | Rows | Flagged rows | Findings | Clean row rate | Decision |
|---|---:|---:|---:|---:|---|
| Injected defects | 1,000 | 30 | 31 | 97.0% | HOLD |
| Clean baseline | 1,000 | 0 | 0 | 100.0% | PASS |

**First investigation:** DQ04 accounts for 21 findings. All reference P999, a key absent from the 100-patient registry. Check whether the registry extract is incomplete or the source has sent the wrong key. Reconcile with the source owner before changing any reference. A valid-looking replacement could link to the wrong patient.

**Counting:** The clean row rate is 1 minus distinct flagged row IDs divided by input rows. Row 3 has a duplicate encounter ID and a missing patient ID. It contributes two findings but only one flagged row. Both members of the duplicate pair are flagged for review.

## Rule catalog

| ID | Dimension | Failure condition |
|---|---|---|
| DQ01 | Completeness | Encounter ID is null |
| DQ02 | Uniqueness | Non-null encounter ID appears more than once |
| DQ03 | Completeness | Patient ID is null |
| DQ04 | Referential integrity | Non-null patient ID is absent from the registry |
| DQ05 | Validity | Admission date is absent or invalid |
| DQ06 | Validity | Supplied discharge date is invalid |
| DQ07 | Consistency | Two valid dates show discharge before admission |
| DQ08 | Completeness | Closed visit has no discharge date |
| DQ09 | Validity | Status is missing or outside open/closed |
| DQ10 | Consistency | Open visit already has a discharge date |

## Data contract and design

- **patients.csv** contains a unique non-null patient_id. Duplicate registry keys abort the run so the join cannot multiply encounters.
- **encounters.csv** contains one source row per visit. row_id is a one-based position within the batch. encounter_id is the expected business key. patient_id links to the registry. admitted and discharged use YYYY-MM-DD. status is open or closed. Only SQL NULL represents missing input in this fixture.
- **exceptions.csv** contains one row per failed check with row_id, encounter_id, rule and issue. **rules.csv** includes zero-count rules. The dashboard ranks failures by count.
- **Engine:** Python generates records and loads an in-memory database. A SQL window count flags duplicates and a left join checks patient references. A Python function validates calendar dates before SQL compares canonical date strings.
- **Automation:** The default command returns success after producing reports, including an expected HOLD. Add `--strict` to return exit code 1 on findings. Empty inputs raise an error. CI runs tests against both fixtures and requires the clean fixture to pass.

## Scope

All records and thresholds are illustrative. The clean fixture skips defect injection and serves as a control. It does not repair the flagged batch. This example does not process real patient data, verify clinical accuracy or establish regulatory compliance. No employer data or proprietary code is included.

## Extension exercise

Add a test for a visit closed on the day of admission. Decide whether the check should pass, document that decision, then add a case in which both dates are missing. Check that the exception count and the count of affected rows reflect your policy.
