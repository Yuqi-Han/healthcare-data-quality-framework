"""Run the standalone portfolio demonstration."""
import argparse
from collections import Counter
from html import escape
from pathlib import Path
from audit import policy, approve, batch, review, FIELDS
from encounters import write_csv, sample, report, validate

ROOT = Path(__file__).resolve().parent
STAGES = ['incident','replay','refresh','recovery']


def export(out, name, header, data):
    write_csv(out/(name+'.csv'),header.split(),data)


def render(out, stage, status, stats, issues, queue, counts):
    template = (ROOT/'audit.html').read_text(encoding='utf8')
    def table(rows):
        return ''.join('<tr>'+''.join('<td>'+escape(str(v))+'</td>' for v in row)+'</tr>'
                       for row in rows)
    values = dict(stage=stage.title(), status=status, rows=sum(r[1] for r in stats),
                  held=sum(r[3]=='HOLD' for r in stats), issues=len(issues),
                  assets=table(stats), flags=table(issues) or '<tr><td colspan="6">No exceptions in this run.</td></tr>',
                  queue=table(queue), pending=counts['pending'], confirmed=counts['confirmed'],
                  false_positive=counts['false_positive'])
    for k,v in values.items():
        template = template.replace('{{'+k+'}}',str(v))
    (out/'dashboard.html').write_text(template, encoding='utf8')


def run(stage):
    if stage not in STAGES:
        raise ValueError('Unknown stage')
    cfg = policy()
    approve(cfg)
    stats, issues = batch(cfg,stage)
    patients, visits = sample(clean=True)
    quality = validate(patients,visits)
    queue = review()
    counts = Counter(r[3] for r in queue)
    status = 'HOLD' if quality or issues else 'PASS'
    out = ROOT/'reports'/stage
    out.mkdir(exist_ok=True,parents=True)
    export(out,'inventory','field classification action weight',
           [(k,cfg[k]['class'],cfg[k]['action'],cfg[k]['weight']) for k in FIELDS])
    export(out,'checkout','asset rows exceptions status',stats)
    export(out,'findings','asset record_key priority score matched_fields changed_fields',issues)
    export(out,'ai_queue','artifact day signal disposition',queue)
    export(out,'encounter_findings','row_id encounter_id rule issue',quality)
    export(out,'decision','request policy_version approval stage asset_rows audit_findings encounter_findings release',
           [(cfg['scope']['request'],cfg['scope']['version'],cfg['scope']['approval'],stage,
             sum(s[1] for s in stats),len(issues),len(quality),status)])
    render(out,stage,status,stats,issues,queue,counts)
    print(f'{stage:10} {status:4} | {len(issues)} asset exceptions | {len(quality)} encounter failures')
    return status


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--stage',choices=STAGES+['all'],default='all')
    parser.add_argument('--strict',action='store_true',help='Exit 1 if any selected stage is held')
    args = parser.parse_args()
    for clean in (False,True):
        patients,rows = sample(clean)
        report(ROOT/'reports'/('clean' if clean else 'demo'),patients,rows,validate(patients,rows))
    decisions = [run(s) for s in STAGES if args.stage in ('all',s)]
    if args.strict and 'HOLD' in decisions:
        raise SystemExit(1)
