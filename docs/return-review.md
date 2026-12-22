# Would you return this file?

An application team needs a masked eligibility extract for testing. The sender says all 100 records arrived. Your job is to decide what still needs attention. Use only the fictional data in this project.

## Reproduce the discrepancy

From the project root, run these commands separately.

```sh
python delivery.py examples/refresh
python delivery.py examples/balanced
```

The refresh stops at detail 10 in east.psv. The email on R0010 matches a reference record assigned to central.psv. The output identifies the field without printing the address. The total premium, membership count and nine sample positions all look normal. Checking just the first few lines or comparing each file with its own reference slice would miss the cross-file match.

The balanced example clears automated controls. Inspect details 1, 21 and 40 in each 40-row part and 1, 11 and 20 in the last part. Count from the first D line. Check the technical key, replacement format, plan code and premium. The H and T lines are outside the detail count.

| Part | Expected details | Expected cents |
|---|---:|---:|
| east.psv | 40 | 403000 |
| west.psv | 40 | 403000 |
| central.psv | 20 | 201500 |

Each D line carries the six fields from the approved policy and a synthetic premium in integer cents. BASIC maps to 8250 and PLUS to 11900. The premium is an additional reconciliation control. A T line contains detail count and total cents. This small format has no quoting or embedded separators.

## Record a simulated handoff

Replace TOKEN below with the fingerprint printed by the balanced run. Pass both flags on the last invocation. The CLI is stateless.

```sh
python delivery.py examples/balanced --review TOKEN
python delivery.py examples/balanced --review TOKEN --receipt TOKEN
```

The transitions are REVIEW_REQUIRED → AWAITING_RECEIPT → ACKNOWLEDGED. A different policy or different file bytes invalidate the previous token. The token identifies the checked content. It cannot authenticate a reviewer or prove a transfer. No network calls occur. The standalone command covers the return folder only. It cannot override the dashboard's broader decision.

Exit code 1 indicates a blocked return. Code 2 means incomplete review or invalid command usage. Code 0 indicates simulated acknowledgment. The separate run.py --strict command evaluates automated checks only.

## Try a failure yourself

```sh
python delivery.py scratch-return --create replay
```

Open scratch-return/east.psv. Increase one premium by a cent and decrease another by a cent. Leave the trailer untouched. Run `python delivery.py scratch-return` again. The total still balances, but the row check reports **Premium changed**. Use a fresh folder for another exercise. Existing folders are never overwritten by --create.

## What goes into the handover?

Use the incident dashboard for a second example. The summary below is short enough for a ticket.

> Hold the return. The west part is empty. The central trailer reports zero cents for 20 details totaling 201500 cents. Please regenerate both parts from the approved source. I will rerun the complete comparison before requesting review.

The dashboard rebuilds its own fixtures. Editing examples/ affects only the folder command. controls.csv lists readable parts, follow_up.csv lists blockers and next actions, and spot_check.csv gives detail positions. A missing or malformed part prevents a complete V&V result. Some sample positions may still be available for diagnosis.

## Boundaries

The fixed manifest, request flag, premium schedule, points and review decisions are invented for this exercise. This is a small in-memory teaching example. It does not process arbitrary payer layouts, authenticate users, retain historical approvals or transmit files. Repeated values can produce many candidate pairs even with expression indexes. A name or date match requires investigation.
