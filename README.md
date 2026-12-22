# Healthcare Data Quality Framework

**Can a masked test dataset still contain source values after a refresh?** This independent portfolio project uses Python and SQLite to test six synthetic representations of a member feed. It checks for residual source values, unexpected changes to business fields and broken encounter relationships. A separate work queue illustrates daily privacy review of AI-generated text.

[Field policy](config/policy.ini) · [V&V SQL](sql/vnv.sql) · [Sample findings](reports/incident/findings.csv) · [Review SOP](docs/runbook.md) · [Encounter checks](docs/encounters.md)

## Run the demo

Extract the entire project. Use Python 3.10+ with SQLite window functions. No external services, credentials, packages or real patient data are needed.

```sh
python run.py
python -m unittest -v
python run.py --stage recovery --strict
```

On Windows, use `py` if needed. Open **reports/incident/dashboard.html** locally and follow the four links at the top. The ZIP contains all reports and runs offline. A GitHub file preview shows HTML source. A single stage refreshes only its own audit folder plus the two encounter reports. On Linux, `bash run_demo.sh` runs tests and the full demo. Run the default command after any changes to rebuild every dashboard.

## What the four runs show

| Stage | Failed asset rows / 600 | Decision | What to investigate |
|---|---:|---|---|
| [Incident](reports/incident/findings.csv) | 4 | HOLD | Three residual fields plus an unintended change to a plan code |
| [Replay](reports/replay/decision.csv) | 0 | PASS | Regenerate the masked set without defects and check all formats again |
| [Refresh](reports/refresh/findings.csv) | 1 | HOLD | After checkout a source member ID and email from a different row reappear together |
| [Recovery](reports/recovery/decision.csv) | 0 | PASS | Regenerate from the approved fixture and repeat the checks |

The 600 asset rows represent **100 synthetic members in six formats**. These are repeatable scenarios, not live events. Replay and recovery start from a fresh generated reference. No software automatically edits an erroneous patient record. The separate encounter example has 1,000 visits, 30 flagged rows and 31 rule failures. Its clean control is used for the release check.

## Control design

1. **Classify and confirm scope.** A versioned INI file describes the six expected fields, their classifications and approved transformations. Unknown columns, unsupported actions or incomplete approval stop the run. Approval is a fixture flag, not a real signature.
2. **Prepare test data.** Replace four fields and retain the technical record key and plan. The adapters exercise SQLite tables, CSV, nested JSON, XML, fixed-width records and an invented EDI-like member segment. Each batch is serialized, decoded, masked and checked after re-encoding. The adapters are in-memory demonstrations, not external file importers.
3. **Check the delivery.** Compare the set of record keys and the transformed field values. An unintended change to a plan code fails checkout even when the privacy score is zero.
4. **Run independent V&V.** SQL compares each output row with every reference row in the same asset. A window function ranks candidates. The top candidate's matched field names appear in the report. A copied pair from a different row is detectable even when record keys remain unchanged.
5. **Review exceptions.** Any protected-field match or unexpected field change blocks release. Empty batches, schema or key defects raise an error. A clean run means only that the specified checks passed. No data is transmitted.
6. **Monitor AI artifacts separately.** A SQL query screens four generated messages. The sample reviewer file resolves two flags. One remains pending. The queue is independent of test-data release and contains no message bodies.

### Why the score is not the release rule

| Signal | Demo points |
|---|---:|
| Member ID | 45 |
| Email | 35 |
| Surname | 15 |
| Birth date | 5 |

A score of 60 or higher prioritizes investigation. The refresh case scores 80. A lone surname match scores 15 and still blocks release. A matching date or name may be coincidental. Review before concluding that a disclosure occurred. These weights are invented for this exercise and are not probabilities.

## Engineering notes

- [Python controls](audit.py) · [Format adapters](formats.py) · [Daily review query](sql/ai_review.sql) · [Review fixtures](config/reviews.csv)
- [Audit tests](test_audit.py) · [Quality tests](test_quality.py) · [CI workflow](.github/workflows/quality.yml)
- CI runs the full scenario set and checks a clean recovery using strict mode. The default command allows expected HOLD scenarios. Strict mode returns 1 on any selected HOLD. Invalid configuration or data raises an error. Do not use outputs from a previous run if a run aborts.
- This demonstration uses known fields, simple transformations and small controlled datasets. The SQL cross join scales quadratically. Independent full-field matching complements an expected-output comparison that shares the masking function. Neither proves de-identification. The text patterns are deliberately narrow. No live databases, PDF/TIFF processing, production EDI parsing, cloud transfers or regulatory certifications are represented.
- All data, scores and example policies are fictional. Do not use this demonstration with real personal data.
