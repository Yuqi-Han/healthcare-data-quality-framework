# Healthcare Data Quality Framework

[![Validation](https://github.com/Yuqi-Han/healthcare-data-quality-framework/actions/workflows/quality.yml/badge.svg)](https://github.com/Yuqi-Han/healthcare-data-quality-framework/actions/workflows/quality.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-5844bc)
![Database](https://img.shields.io/badge/SQL-SQLite-232443)
![Data](https://img.shields.io/badge/Data-Synthetic-137464)

A refreshed test file can pass a row count check and still contain sensitive source values. This demo catches that failure by looking up protected values across the entire batch, including other files.

**Start with the return review.** Run `python delivery.py examples/refresh` to investigate a file that balances to the cent but still fails. Then try `python delivery.py examples/balanced` to see what a reviewer checks before handoff. [Walk through the case](docs/return-review.md).

[Workflow diagrams](docs/workflows.md) · [Validation SQL](sql/vnv.sql) · [Sample findings](reports/incident/findings.csv) · [Review guide](docs/runbook.md)

![Initial masking review with four blocked records across six file and database formats](docs/dashboard.png)

## What stops a release?

```mermaid
flowchart TD
    A[Approved field policy] --> B[Mask six synthetic copies]
    B --> C[Verify retained fields and keys]
    B --> D[Check for source values]
    G[Reconcile three return files] --> F
    E[Check encounter integrity] --> F{Any findings?}
    C --> F
    D --> F
    F -->|Yes| G[HOLD for investigation]
    F -->|No| H[PASS • manual review required]
    style B fill:#e8e2ff,color:#332171,stroke:#7563bb
    style G fill:#ffe2d5,color:#712710,stroke:#c45a39
    style H fill:#c8f2df,color:#143b33,stroke:#258473
```

Try **03 Refresh** to see a cross-row match. Return to **01 Incident** and filter for **Fixed** to see a different failure. The plan field changed even though the privacy score is zero. Expand the SQL panel to inspect the exact query used by the validator.

## Run the demo

Extract the entire project. Use Python 3.10+ with SQLite window functions. No external services, credentials, packages or real patient data are needed.

```sh
python run.py
python -m unittest -v
python run.py --stage recovery --strict
```

On Windows, use `py` if needed. Open **reports/index.html** locally and follow the scenario links at the top. The ZIP contains all reports and runs offline. A GitHub file preview shows HTML source. A single stage refreshes only its own audit folder plus the two encounter reports. On Linux, `bash run_demo.sh` runs tests and the full demo. Run the default command after any changes to rebuild every dashboard.

## What the four runs show

| Stage | Failed asset rows / 600 | Decision | What to investigate |
|---|---:|---|---|
| [Incident](reports/incident/findings.csv) | 4 | HOLD | Three residual fields plus an unintended change to a plan code |
| [Replay](reports/replay/decision.csv) | 0 | PASS | Regenerate the masked set without defects and check all formats again |
| [Refresh](reports/refresh/findings.csv) | 1 | HOLD | After checkout a source member ID and email from a different row reappear together |
| [Recovery](reports/recovery/decision.csv) | 0 | PASS | Regenerate from the approved fixture and repeat the checks |

The 600 asset rows represent **100 synthetic members in six formats**. These are repeatable scenarios, not live events. Replay and recovery start from a fresh generated reference. No software automatically edits an erroneous patient record. The separate encounter example has 1,000 visits, 30 flagged rows and 31 rule failures. Its clean control is used for the release check.

## File return controls

The separate return check uses the same 100 members in three pipe-delimited parts. These checks are outside the 600-row metric. During the incident, an empty part and a bad trailer leave V&V incomplete. On refresh, a single email crosses parts and scores 35. The six-format CSV case independently scores 80. PASS means the automated checks cleared. The handoff remains open for review.

[Return checks](delivery.py) · [Tests](test_delivery.py) · [Control totals](reports/incident/controls.csv) · [Follow-up actions](reports/incident/follow_up.csv)

## Control design

1. **Classify and confirm scope.** A versioned INI file describes the six expected fields, their classifications and approved transformations. Unknown columns, unsupported actions or incomplete approval stop the run. Approval is a fixture flag, not a real signature.
2. **Prepare test data.** Replace four fields and retain the technical record key and plan. The adapters exercise SQLite tables, CSV, nested JSON, XML, fixed-width records and an invented EDI-like member segment. Each batch is serialized, decoded, masked and checked after re-encoding. The adapters are in-memory demonstrations, not external file importers.
3. **Check the delivery.** Compare the set of record keys and the transformed field values. An unintended change to a plan code fails checkout even when the privacy score is zero.
4. **Run independent V&V.** Four indexed joins look up source values. The score comes from the strongest single source row. The report lists all fields with a hit, even when different rows contributed them. A copied pair from a different row is detectable even when record keys remain unchanged.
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
- This demonstration uses known fields, simple transformations and small controlled datasets. Frequent names and dates can still generate large joins. Independent full-field matching complements an expected-output comparison that shares the masking function. Neither proves de-identification. The text patterns are deliberately narrow. No live databases, PDF/TIFF processing, production EDI parsing, cloud transfers or regulatory certifications are represented.
- All data, scores and example policies are fictional. Do not use this demonstration with real personal data.

## Publishing the dashboard

The optional *Publish synthetic dashboards* workflow runs manually on main. Select GitHub Actions as the Pages source in repository settings, then run that workflow. It publishes the contents of reports/ including downloadable synthetic CSVs. Inspect the directory before deploying. The default push workflow only tests the project.

## Design notes

- Python generates six standalone pages from [one layout](web/layout.html) and [one stylesheet](web/style.css). No third-party scripts are required.
- The token map uses sorted distinct member keys so input order does not change aliases within the same batch. A change in membership can still change tokens.
- Rebuild with `python run.py` after editing templates. Keep the extracted folder together for navigation and downloads.
