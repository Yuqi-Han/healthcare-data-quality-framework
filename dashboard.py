from html import escape
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
PAGES = {
    "incident": (
        "01 Incident",
        "Initial masking review",
        "Three source values survived masking. A fourth record lost its original plan code.",
    ),
    "replay": (
        "02 Replay",
        "Masking replay",
        "The same six formats were rebuilt without the injected defects. Check the refresh next.",
    ),
    "refresh": (
        "03 Refresh",
        "Source values returned",
        "A CSV refresh copied a member ID and email from another source row. Their combined score is 80.",
    ),
    "recovery": (
        "04 Recovery",
        "Recovery review",
        "The regenerated batch passed checkout and source comparison across all six formats.",
    ),
    "demo": (
        "Encounter audit",
        "Encounter exceptions",
        "One unmapped patient key accounts for 21 findings. Check the registry extract before changing any links.",
    ),
    "clean": (
        "Clean control",
        "Encounter baseline",
        "The control dataset contains no injected defects. All visits pass the ten encounter checks.",
    ),
}


def layout(filename, **values):
    source = (ROOT / filename).read_text(encoding="utf8")
    return re.sub(r"{{(\w+)}}", lambda match: values[match[1]], source)


def highlight(query):
    text = (ROOT / "sql" / query).read_text(encoding="utf8")
    tokens = re.compile(r":\w+|\b\w+\b")
    keywords = set(
        "SELECT FROM WHERE WITH AS CROSS LEFT JOIN ON OVER ORDER BY PARTITION AND OR NOT IS NULL DESC".split()
    )

    def style(match):
        word = match[0]
        if word.upper() in keywords:
            color = "kw"
        elif word.lower() in (
            "count",
            "row_number",
            "lower",
            "upper",
            "trim",
            "valid_date",
        ):
            color = "fn"
        elif word.isdigit():
            color = "num"
        elif word.startswith(":"):
            color = "param"
        else:
            return word
        return f'<span class="{color}">{word}</span>'

    return tokens.sub(style, escape(text, quote=False))


def table(headers, rows):
    def cell(value):
        label = escape(str(value or "—") if value != 0 else "0")
        if label in {"PASS", "HOLD", "pending", "confirmed", "false_positive"}:
            label = f'<span class="tag {label}">{label.replace("_"," ")}</span>'
        return f"<td>{label}</td>"

    head = "".join(f'<th scope="col">{h}</th>' for h in headers)
    body = "".join("<tr>" + "".join(map(cell, row)) + "</tr>" for row in rows)
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def chart(data):
    peak = max([1, *[n for label, n in data]])
    return "".join(
        f'<span>{escape(label)}</span><div class="track"><div class="fill {("fail" if count and count==peak else "")}" style="width:{count/peak:.2%}"></div></div><strong>{count}</strong>'
        for label, count in data
    )


def flow(*labels):
    steps = "".join(
        f'<div class="step"><small>0{i}</small><strong>{label}</strong></div>'
        for i, label in enumerate(labels, 1)
    )
    return f'<div class="flow">{steps}</div>'


def write_page(out, status, metrics, content, query, logic, links):
    stage = out.name
    _, title, intro = PAGES[stage]
    nav = "".join(
        f'<a href="../{key}/dashboard.html" '
        + ('aria-current="page"' if key == stage else "")
        + f">{page[0]}</a>"
        for key, page in PAGES.items()
    )
    cards = "".join(
        f'<div class="metric"><small>{name}</small><strong>{n}</strong></div>'
        for name, n in metrics
    )
    wave = "".join(
        f'<path d="M 5 {215-i*4} C 115 {212-i*9} 145 {-50+i*6} 355 {38+i*6}" stroke="{color}" stroke-width="1.6" fill="none"/>'
        for i, color in enumerate(["#9e91ee"] * 10 + ["#ffad83"] * 3 + ["#77d8be"] * 9)
    )
    downloads = "".join(
        f'<a href="{name}.csv" download>{desc} ↓</a>' for name, desc in links
    )
    page = layout(
        "web/layout.html",
        css=(ROOT / "web/style.css").read_text(encoding="utf8"),
        title=title,
        nav=nav,
        wave=wave,
        status=status,
        intro=intro,
        label="Encounter integrity" if query == "checks.sql" else "Test data release",
        metrics=cards,
        content=content,
        query=query,
        logic=logic,
        code=highlight(query),
        links=downloads,
    )
    (out / "dashboard.html").write_text(page, encoding="utf8")


def audit_page(out, status, stats, issues, queue, delivery, handoff):
    total = sum(row[1] for row in stats)
    metrics = [
        ("Asset rows", total),
        ("Formats", len(stats)),
        ("Flagged rows", len(issues)),
        ("Clean rows", f"{1-len(issues)/total:.2%}"),
    ]
    dropdown = ""
    exceptions = ""
    if issues:
        options = "".join(
            f"<option>{escape(fmt)}</option>" for fmt in sorted({r[0] for r in issues})
        )
        dropdown = f'<select aria-label="Filter by format" id="filter"><option value="All">All</option>{options}</select>'
        exceptions = (
            '<div id="results">'
            + table(
                [
                    "Format",
                    "Record",
                    "Reason",
                    "Score",
                    "Source matches",
                    "Unexpected changes",
                ],
                issues,
            )
            + "</div>"
        )
    content = layout(
        "audit.html",
        handoff=handoff.replace("_", " ").title(),
        totals=table(
            ["Part", "Expected rows", "Read", "Trailer rows", "Read ¢", "Trailer ¢"],
            delivery.totals,
        ),
        next_steps=(
            table(
                ["Part", "Issue", "Next action"],
                [(f.file, f.problem, f.action) for f in delivery.findings],
            )
            if delivery.findings
            else "<p>Review the first, middle and last detail in each file. Record your decision before requesting a receipt.</p>"
        ),
        bars=chart([(r[0], r[2]) for r in stats]),
        queue=table(
            ["Artifact", "Signal", "Review"], [(a, s, d) for a, day, s, d in queue]
        ),
        filter=dropdown,
        exceptions=exceptions,
        reason=(
            "Scores rank source matches. A changed plan can block release with a score of zero."
            if issues
            else "No differences found across the six copies of the 100-member fixture."
        ),
        flow=flow("Approve scope", "Mask records", "Compare fields", status),
        assets=table(["Format", "Rows", "Flagged", "Decision"], stats),
    )
    write_page(
        out,
        status,
        metrics,
        content,
        "vnv.sql",
        "Indexed field lookups find matching source rows. The score uses the strongest single candidate. The field list includes all candidates.",
        [
            ("findings", "Findings"),
            ("follow_up", "Return issues"),
            ("inventory", "Field policy"),
            ("decision", "Decision"),
            ("encounter_findings", "Encounter findings"),
        ],
    )


def encounter_page(out, status, n, affected, summary, findings):
    metrics = [
        ("Visits", f"{n:,}"),
        ("Flagged rows", affected),
        ("Findings", findings),
        ("Clean rows", f"{1-affected/n:.1%}"),
    ]
    content = layout(
        "template.html",
        bars=chart([(f"{k} · {label}", count) for k, label, count in summary]),
        flow=flow("Load visits", "Run ten checks", "Count distinct rows", status),
    )
    write_page(
        out,
        status,
        metrics,
        content,
        "checks.sql",
        "A window count detects duplicates. A left join retains visits with an unknown patient key.",
        [
            ("exceptions", "Exceptions"),
            ("encounters", "Visits"),
            ("patients", "Patient keys"),
        ],
    )
