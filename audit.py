import configparser
import csv
import sqlite3
from datetime import date, timedelta
from pathlib import Path
from formats import FIELDS, FORMATS, roundtrip

ROOT = Path(__file__).resolve().parent
PROTECTED = ("member_id", "email", "surname", "birth_date")
ACTIONS = dict(zip(FIELDS, ("keep", "token", "substitute", "replace", "shift", "keep")))


def policy():
    config = configparser.ConfigParser()
    config.read(ROOT / "config/policy.ini", encoding="utf8")
    return config


def approve(cfg):
    if "scope" not in cfg or not cfg["scope"].get("version", "").strip():
        raise ValueError("Provide a request and policy version")
    scope = cfg["scope"]
    if scope["approval"] != "approved" or not scope["request"].strip():
        raise ValueError("Scope is not approved")
    if set(cfg.sections()) != set(FIELDS) | {"scope"}:
        raise ValueError("Metadata drift")
    for k in FIELDS:
        if cfg[k]["action"] != ACTIONS[k] or not cfg[k]["class"].strip():
            raise ValueError("Unsupported field policy")
    weights = {k: cfg[k].getint("weight") for k in FIELDS}
    if (
        sum(weights.values()) != 100
        or any(weights[k] <= 0 for k in PROTECTED)
        or any(weights[k] for k in ("plan", "record_id"))
        or not 1 <= scope.getint("review_threshold") <= 100
    ):
        raise ValueError("Invalid scoring policy")


def source():
    return [
        dict(
            record_id=f"R{i:04}",
            member_id=f"M{i:05}",
            surname=f"Demo{i:03}",
            email=f"source{i}@example.invalid",
            birth_date=str(date(1970, 1, 1) + timedelta(days=i)),
            plan=("BASIC", "PLUS")[i % 2],
        )
        for i in range(1, 101)
    ]


def mask(rows, cfg):
    approve(cfg)
    if not rows or any(
        set(row) != set(FIELDS) or not all(v.strip() for v in row.values())
        for row in rows
    ):
        raise ValueError("Missing data or unexpected schema")
    tokens = {key: i for i, key in enumerate(sorted({r["member_id"] for r in rows}), 1)}
    result = []
    for row in rows:
        i = tokens[row["member_id"]]
        values = {
            "token": f"T{i:05}",
            "substitute": f"Alias{i:03}",
            "replace": f"test{i}@example.invalid",
            "shift": str(date.fromisoformat(row["birth_date"]) + timedelta(days=730)),
        }
        result.append({k: values.get(cfg[k]["action"], row[k]) for k in FIELDS})
    return result


def compare(original, target, cfg):
    expected = {r["record_id"]: r for r in mask(original, cfg)}
    if len(expected) != len(original):
        raise ValueError("Duplicate source key")
    ids = [r["record_id"] for r in target]
    if len(set(ids)) != len(ids) or set(ids) != set(expected):
        raise ValueError("Checkout failed: missing, extra or duplicate rows")
    if any(
        set(r) != set(FIELDS) or not all(v.strip() for v in r.values()) for r in target
    ):
        raise ValueError("Checkout failed: invalid fields")
    db = sqlite3.connect(":memory:")
    try:
        for name, data in [("reference", original), ("target", target)]:
            db.execute(f"CREATE TABLE {name} (" + ",".join(FIELDS) + ")")
            db.executemany(
                f"INSERT INTO {name} VALUES (?,?,?,?,?,?)",
                [tuple(r[k] for k in FIELDS) for r in data],
            )
        for field in PROTECTED:
            expr = {
                "member_id": "upper(trim(member_id))",
                "birth_date": "birth_date",
            }.get(field, f"lower(trim({field}))")
            db.execute(f"CREATE INDEX lookup_{field} ON reference ({expr})")
        weights = {k: cfg[k].getint("weight") for k in PROTECTED}
        best = {
            r[0]: r[1:] for r in db.execute((ROOT / "sql/vnv.sql").read_text(), weights)
        }
    finally:
        db.close()
    issues = []
    for row in target:
        key = row["record_id"]
        score, *bits = best.get(key, (0, 0, 0, 0, 0))
        changed = [k for k in FIELDS if row[k] != expected[key][k]]
        hits = [k for k, v in zip(PROTECTED, bits) if v]
        if hits or changed:
            reason = (
                "HIGH_MATCH"
                if score >= cfg["scope"].getint("review_threshold")
                else ("RESIDUAL" if hits else "CHECKOUT")
            )
            issues.append((key, reason, score, "|".join(hits), "|".join(changed)))
    return issues


def batch(cfg, scenario):
    rows = source()
    summary, findings = [], []
    for fmt in FORMATS:
        ref = roundtrip(fmt, rows)
        if ref != rows:
            raise ValueError("Source round trip changed data")
        target = mask(ref, cfg)
        if scenario == "incident":
            if fmt == "SQLite":
                target[0]["surname"] = ref[0]["surname"]
            if fmt == "JSON":
                target[2]["email"] = ref[2]["email"]
            if fmt == "Fixed":
                target[4]["plan"] = "BASIC"
            if fmt == "EDI-like":
                target[7]["birth_date"] = ref[7]["birth_date"]
        if scenario == "refresh" and fmt == "CSV":
            # Copied from a different row after an initially successful checkout.
            for k in ("member_id", "email"):
                target[9][k] = ref[24][k]
        issues = compare(ref, roundtrip(fmt, target), cfg)
        findings.extend((fmt,) + row for row in issues)
        summary.append((fmt, len(ref), len(issues), "HOLD" if issues else "PASS"))
    return summary, findings


def review(decisions=None):
    db = sqlite3.connect(":memory:")
    try:
        db.execute("CREATE TABLE artifacts(artifact_id PRIMARY KEY,run_day,body)")
        db.execute("CREATE TABLE decisions(artifact_id PRIMARY KEY,decision)")
        messages = [
            "Contact source1@example.invalid",
            "Example: user@example.invalid",
            "Check M00004",
            "Summary contains no identifiers",
        ]
        db.executemany(
            "INSERT INTO artifacts VALUES (?,?,?)",
            [(f"A{i:02}", "2026-01-12", s) for i, s in enumerate(messages, 1)],
        )
        with (decisions or ROOT / "config/reviews.csv").open(encoding="utf8") as f:
            for item in csv.DictReader(f):
                if (
                    item["decision"] not in ("confirmed", "false_positive")
                    or not item["reason"].strip()
                ):
                    raise ValueError("Review requires a disposition and reason")
                db.execute(
                    "INSERT INTO decisions VALUES (?,?)",
                    (item["artifact_id"], item["decision"]),
                )
        queue = db.execute((ROOT / "sql/ai_review.sql").read_text()).fetchall()
        reviewed = {r[0] for r in db.execute("SELECT artifact_id FROM decisions")}
        if reviewed - {r[0] for r in queue}:
            raise ValueError("Review references an unknown or unflagged artifact")
        return queue
    finally:
        db.close()
