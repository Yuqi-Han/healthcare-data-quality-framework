"""Reconcile a synthetic eligibility return against its approved request."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from audit import approve, compare, mask, policy, source
from formats import FIELDS

# The request specifies the split, not the directory we happen to receive.
PARTS = {"east.psv": 40, "west.psv": 40, "central.psv": 20}
HEADER = "|".join(("H", *FIELDS, "premium_cents"))


@dataclass(frozen=True)
class Finding:
    file: str
    problem: str
    action: str


@dataclass
class Checkout:
    totals: list
    samples: list
    findings: list[Finding]
    fingerprint: str

    def flag(self, name, problem, action):
        self.findings.append(Finding(name, problem, action))

    @property
    def status(self):
        return "HOLD" if self.findings else "PASS"

    def handoff(self, review="", receipt=""):
        if self.findings:
            return "BLOCKED"
        if review != self.fingerprint:
            return "REVIEW_REQUIRED"
        if receipt != self.fingerprint:
            return "AWAITING_RECEIPT"
        return "ACKNOWLEDGED"


def split(rows):
    start = 0
    for name, size in PARTS.items():
        yield name, rows[start : start + size]
        start += size
    if start != len(rows):
        raise ValueError("Request and source counts differ")


def premium(row):
    return {"BASIC": 8250, "PLUS": 11900}[row["plan"]]


def encode(rows):
    lines = [HEADER]
    for row in rows:
        lines.append("|".join(["D", *(row[k] for k in FIELDS), str(premium(row))]))
    lines.append(f"T|{len(rows)}|{sum(map(premium, rows))}")
    return ("\n".join(lines) + "\n").encode()


def fixture(stage, cfg):
    rows = mask(source(), cfg)
    if stage == "refresh":
        # A value from the last part returns in the first. File totals still balance.
        rows[9]["email"] = source()[90]["email"]
    files = {name: encode(part) for name, part in split(rows)}
    if stage == "incident":
        files["west.psv"] = b""
        files["central.psv"] = files["central.psv"].rsplit(b"|", 1)[0] + b"|0\n"
    return files


def decode(payload):
    lines = payload.decode("utf-8-sig").splitlines()
    if len(lines) < 3 or lines[0] != HEADER:
        raise ValueError("Missing details or incorrect header")
    tag, count, amount = lines[-1].split("|")
    if tag != "T" or not count.isdecimal() or not amount.isdecimal():
        raise ValueError("Invalid trailer")
    details = []
    for line in lines[1:-1]:
        tag, *values, cents = line.split("|")
        if tag != "D" or not cents.isdecimal() or not all(x.strip() for x in values):
            raise ValueError("Invalid detail")
        details.append((dict(zip(FIELDS, values, strict=True)), int(cents)))
    return details, int(count), int(amount)


def inspect_part(name, reference, data, result):
    """Only return records with a trustworthy key set for the batch comparison."""
    try:
        details, count, amount = decode(data)
    except ValueError:
        result.flag(
            name,
            "Invalid layout",
            "Check the header, delimiters, details and trailer.",
        )
        return []
    total = sum(cents for _, cents in details)
    result.totals.append((name, len(reference), len(details), count, total, amount))
    if len(reference) != len(details) or count != len(details) or total != amount:
        result.flag(
            name,
            "Control totals differ",
            "Reconcile detail count and cents before rebuilding the trailer.",
        )
    expected = {r["record_id"]: premium(r) for r in reference}
    keys = [row["record_id"] for row, _ in details]
    if set(keys) != set(expected) or len(keys) != len(expected):
        result.flag(
            name,
            "Key mismatch",
            "Check for duplicates, missing keys or records in the wrong part.",
        )
        return []
    if any(expected[row["record_id"]] != cents for row, cents in details):
        result.flag(
            name,
            "Premium changed",
            "Compare individual payments with the approved source.",
        )
    for i in sorted({0, len(keys) // 2, len(keys) - 1}):
        result.samples.append((name, i + 1, keys[i]))
    return [row for row, _ in details]


def checkout(files, cfg):
    approve(cfg)
    original = source()
    # Bind the simulated review to the request, rules, reference and actual bytes.
    digest = sha256(encode(original))
    for section in sorted(cfg.sections()):
        digest.update(repr((section, sorted(cfg[section].items()))).encode())
    result = Checkout([], [], [], "")
    if files.keys() - PARTS.keys():
        result.flag(
            "Batch", "Unexpected file", "Reconcile the folder with the request."
        )
    targets = []
    owners = {}
    for name, reference in split(original):
        data = files.get(name)
        if not data:
            result.flag(
                name,
                "Missing file" if data is None else "Empty file",
                "Request a complete replacement.",
            )
            continue
        digest.update(name.encode() + sha256(data).digest())
        for row in inspect_part(name, reference, data, result):
            owners[row["record_id"]] = name
            targets.append(row)
    if len(targets) == len(original):
        for key, reason, score, hits, changed in compare(original, targets, cfg):
            result.flag(
                owners[key],
                f"{key} · {reason} ({score})",
                f"Recheck {hits or changed} against the full batch and regenerate.",
            )
    else:
        result.flag(
            "Batch",
            "V&V incomplete",
            "Restore all parts and rerun the full comparison.",
        )
    result.fingerprint = digest.hexdigest()
    return result


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="Inspect a local synthetic return. No files are sent."
    )
    parser.add_argument("folder", type=Path)
    parser.add_argument(
        "--create",
        choices=["incident", "replay", "refresh", "recovery"],
        help="Create a new example folder first",
    )
    parser.add_argument(
        "--review", default="", help="Fingerprint checked by the demo reviewer"
    )
    parser.add_argument(
        "--receipt",
        default="",
        help="Fingerprint acknowledged by the simulated recipient",
    )
    args = parser.parse_args()
    cfg = policy()
    if args.create:
        if args.folder.exists():
            parser.error("Choose a new folder. Existing folders are left untouched.")
        args.folder.mkdir(parents=True)
        for name, data in fixture(args.create, cfg).items():
            (args.folder / name).write_bytes(data)
    if not args.folder.is_dir():
        parser.error("Folder missing. Use --create replay to prepare a clean example.")
    files = {}
    for path in args.folder.iterdir():
        if path.is_symlink() or not path.is_file():
            parser.error("Only regular files are allowed.")
        files[path.name] = path.read_bytes() if path.name in PARTS else b""
    result = checkout(files, cfg)
    state = result.handoff(args.review, args.receipt)
    print(result.status, state)
    for item in result.findings:
        print(f"{item.file} | {item.problem} | {item.action}")
    if result.findings:
        return 1
    for name, line, key in result.samples:
        print(f"{name} · detail {line} · {key}")
    print("Batch fingerprint", result.fingerprint)
    if state == "REVIEW_REQUIRED":
        print(
            "Check the sample positions. Supply --review with this fingerprint to simulate sign-off."
        )
    elif state == "AWAITING_RECEIPT":
        print(
            "Keep --review and add --receipt with the same fingerprint to simulate receipt."
        )
    return 0 if state == "ACKNOWLEDGED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
