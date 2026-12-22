"""Reproducible encounter-quality demo. No network or external packages."""
import argparse
import csv
import sqlite3
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RULES = {
    'DQ01': 'Missing encounter ID',
    'DQ02': 'Duplicate encounter ID',
    'DQ03': 'Missing patient ID',
    'DQ04': 'Unknown patient reference',
    'DQ05': 'Missing or invalid admission date',
    'DQ06': 'Invalid discharge date',
    'DQ07': 'Discharge before admission',
    'DQ08': 'Closed visit without discharge',
    'DQ09': 'Unknown visit status',
    'DQ10': 'Open visit with discharge',
}


def valid_date(value):
    try:
        return date.fromisoformat(value).isoformat() == value
    except (ValueError, TypeError):
        return False


def sample(clean=False):
    patients = [f'P{i:03}' for i in range(100)]
    rows = []
    for i in range(1000):
        start = date(2025, 1, 1) + timedelta(days=i % 350)
        end = start + timedelta(days=i % 5)
        rows.append([f'E{i:04}', patients[i % 100], str(start),
                     str(end) if i % 7 else None, 'closed' if i % 7 else 'open'])
    if not clean:
        rows[0][0] = None
        rows[1][0] = rows[2][0]
        rows[2][1] = None
        rows[3][1] = 'P999'
        rows[4][2] = '2025-02-30'
        rows[5][3] = 'invalid'
        rows[6][3] = '2024-12-31'
        rows[8][3] = None
        rows[9][4] = 'unknown'
        rows[14][3] = '2025-01-17'
        for i in range(30, 50):
            rows[i][1] = 'P999'
    return patients, rows


def validate(patients, rows):
    if not patients or not rows:
        raise ValueError('Empty input cannot pass validation')
    db = sqlite3.connect(':memory:')
    try:
        db.row_factory = sqlite3.Row
        db.create_function('valid_date', 1, valid_date)
        db.execute('CREATE TABLE patients(patient_id TEXT NOT NULL PRIMARY KEY)')
        db.execute('CREATE TABLE encounters(row_id INTEGER PRIMARY KEY, encounter_id TEXT, patient_id TEXT, admitted TEXT, discharged TEXT, status TEXT)')
        db.executemany('INSERT INTO patients VALUES (?)', [(p,) for p in patients])
        db.executemany('INSERT INTO encounters VALUES (?,?,?,?,?,?)',
                       [(i, *row) for i, row in enumerate(rows, 1)])
        checked = db.execute((ROOT / 'sql/checks.sql').read_text(encoding='utf8'))
        return [(r['row_id'], r['encounter_id'], key, label)
                for r in checked for key, label in RULES.items() if r[key]]
    finally:
        db.close()


def write_csv(path, fields, records):
    with path.open('w', newline='', encoding='utf8') as file:
        writer = csv.writer(file)
        writer.writerow(fields)
        writer.writerows(records)


def report(out, patients, rows, issues):
    out.mkdir(exist_ok=True, parents=True)
    write_csv(out/'patients.csv', ['patient_id'], [(p,) for p in patients])
    write_csv(out/'encounters.csv', ['row_id','encounter_id','patient_id','admitted','discharged','status'],
              [(i,*row) for i,row in enumerate(rows, 1)])
    write_csv(out/'exceptions.csv', ['row_id','encounter_id','rule','issue'], issues)
    n = len(rows)
    affected = len({i[0] for i in issues})
    summary = [(k, label, sum(i[2] == k for i in issues)) for k,label in RULES.items()]
    summary.sort(key=lambda r: -r[2])
    write_csv(out/'rules.csv', ['rule','description','failed_rows'], summary)
    status = 'HOLD' if issues else 'PASS'
    cards = ''.join(f'<div>{name}<strong>{value}</strong></div>' for name,value in
                    [('Encounters', f'{n:,}'), ('Flagged rows', affected),
                     ('Findings',len(issues)), ('Clean rows', f'{(n-affected)/n:.1%}')])
    peak = max(1,summary[0][2])
    bars = ''.join(f'<tr><td>{key}</td><td>{label}</td><td><i style="width:{100*count/peak}%"></i></td><th>{count}</th></tr>'
                   for key,label,count in summary)
    page = (ROOT/'template.html').read_text(encoding='utf8')
    for tag, value in [('STATUS',status),('CARDS',cards),('BARS',bars)]:
        page = page.replace('{{'+tag+'}}',value)
    (out/'dashboard.html').write_text(page,encoding='utf8')
    print(f'{status} | {n} rows | {affected} flagged | {len(issues)} findings | {out}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--clean', action='store_true', help='Generate the original clean fixture')
    parser.add_argument('--strict', action='store_true', help='Exit 1 if findings exist')
    args = parser.parse_args()
    patients, rows = sample(args.clean)
    issues = validate(patients, rows)
    report(ROOT/'reports'/('clean' if args.clean else 'demo'), patients, rows, issues)
    if args.strict and issues:
        raise SystemExit(1)
