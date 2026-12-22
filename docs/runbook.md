# Operator guide | Synthetic test-data review

## 1 · Confirm scope
Read the ticket and policy version in config/policy.ini. Compare the six entries with reports/incident/inventory.csv. Confirm two retained fields and four transformed fields. Test a pending approval in a disposable copy. No new decision should be accepted if the process aborts. Restore the configuration before proceeding.

## 2 · Review initial checkout
Run `python run.py`. Read reports/incident/decision.csv, checkout.csv and findings.csv. Resolve by synthetic asset, record key and field. Do not copy source values into a ticket.

| Asset | Issue | Action in the exercise |
|---|---|---|
| SQLite | Surname survived masking | Check the field mapping |
| JSON | Contact field retained | Inspect the member node and reconstruction |
| Fixed | Plan code changed | Check retained fields and alignment |
| EDI-like | Original date retained | Check segment positions and date rules |

The sample fixed-width record uses widths 6, 8, 14, 32, 10 and 6. An overlong field aborts rather than being truncated. The EDI-like fixture uses a fictional MBR segment and does not implement X12.

## 3 · Re-run and monitor
Compare replay with refresh. CSV R0010 scores 80 because both ID and email match one reference row. Investigate the refresh source, isolate the batch and request regeneration. Check the recovery decision before closing. To simulate a blocking job run `python run.py --stage refresh --strict` and expect exit code 1. Use recovery instead to expect 0.

## 4 · Daily AI review
Read ai_queue.csv. A01 is confirmed in this fictional screening exercise. A02 is an example placeholder. A03 requires review. A04 has no detected signal. Record each reviewed item in config/reviews.csv with a reason. In a demo copy, add A03 only after considering that a pattern alone is not proof. Regenerate and verify the disposition. Decisions are simulated manual inputs, not model predictions.

## 5 · Evidence and handover
Report ticket, version, assets checked, exception counts, affected field names, owner action and next run. The audit findings retain technical fixture keys only. The separate encounter folder contains synthetic example inputs. Reports are overwritten by stage. Copy a completed run to a separate dated folder if a historical snapshot is needed. No notification or delivery is sent automatically.

## Suggested follow-up
Add a test where the same identifier appears in two source records, then test how the demo handles changed input ordering. Additive weights can hide secondary candidates in the top-match explanation. Assess whether reviewers need a separate candidate count. For any scale-up, replace the cross join with a benchmarked candidate lookup.
