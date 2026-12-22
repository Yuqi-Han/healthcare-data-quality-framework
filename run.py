import argparse
from dataclasses import astuple
from delivery import checkout, fixture
from dashboard import audit_page
from pathlib import Path
from audit import policy, approve, batch, review, FIELDS
from encounters import write_csv, sample, report, validate

ROOT = Path(__file__).resolve().parent
STAGES = ["incident", "replay", "refresh", "recovery"]


def export(out, name, header, data):
    write_csv(out / (name + ".csv"), header.split(), data)


def run(stage):
    if stage not in STAGES:
        raise ValueError("Unknown stage")
    cfg = policy()
    approve(cfg)
    stats, issues = batch(cfg, stage)
    patients, visits = sample(clean=True)
    quality = validate(patients, visits)
    queue = review()
    delivery = checkout(fixture(stage, cfg), cfg)
    status = "HOLD" if quality or issues or delivery.findings else "PASS"
    handoff = "BLOCKED" if status == "HOLD" else delivery.handoff()
    actions = {
        "pending": "Inspect context",
        "confirmed": "Escalate for follow-up",
        "false_positive": "Retain review rationale",
    }
    out = ROOT / "reports" / stage
    out.mkdir(exist_ok=True, parents=True)
    export(
        out,
        "inventory",
        "field classification action weight",
        [(k, cfg[k]["class"], cfg[k]["action"], cfg[k]["weight"]) for k in FIELDS],
    )
    export(out, "checkout", "asset rows exceptions status", stats)
    export(
        out,
        "findings",
        "asset record_key priority score matched_fields changed_fields",
        issues,
    )
    export(
        out,
        "ai_queue",
        "artifact day signal disposition next_action",
        [(*item, actions[item[-1]]) for item in queue],
    )
    export(
        out,
        "controls",
        "file expected_rows actual_rows trailer_rows actual_cents trailer_cents",
        delivery.totals,
    )
    export(
        out, "follow_up", "file problem next_action", map(astuple, delivery.findings)
    )
    export(out, "spot_check", "file detail_number record_key", delivery.samples)
    export(out, "encounter_findings", "row_id encounter_id rule issue", quality)
    export(
        out,
        "decision",
        "request policy_version approval stage asset_rows audit_findings encounter_findings release delivery_findings handoff",
        [
            (
                cfg["scope"]["request"],
                cfg["scope"]["version"],
                cfg["scope"]["approval"],
                stage,
                sum(s[1] for s in stats),
                len(issues),
                len(quality),
                status,
                len(delivery.findings),
                handoff,
            )
        ],
    )
    audit_page(out, status, stats, issues, queue, delivery, handoff)
    print(
        f"{stage:10} {status:4} | {len(issues)} asset exceptions | {len(quality)} encounter failures | {len(delivery.findings)} delivery findings | {handoff}"
    )
    return status


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=STAGES + ["all"], default="all")
    parser.add_argument(
        "--strict", action="store_true", help="Exit 1 if any selected stage is held"
    )
    args = parser.parse_args()
    for clean in (False, True):
        patients, rows = sample(clean)
        report(
            ROOT / "reports" / ("clean" if clean else "demo"),
            patients,
            rows,
            validate(patients, rows),
        )
    decisions = [run(s) for s in STAGES if args.stage in ("all", s)]
    if args.strict and "HOLD" in decisions:
        raise SystemExit(1)
