"""Separate supervised allocation. Costs include current session delta and helpers."""
import argparse, csv, json, os
from decimal import Decimal
from cost import charges
from report import row
from trial import HERE, TEMP, run, inputs, digest, PRIVATE

RESULTS=TEMP/'oe-merge-0407-results'
BASE='Merge-04-07'
REPORT=HERE.parents[2]/'research/orchestrator-iterations'


def reconcile(helpers,save=False):
    count,usd=charges(os.environ['OPENCODE_SESSION_ID'])
    if count<184 or usd<Decimal('11.1039816'):
        raise ValueError('different supervisor; reconcile original allocation first')
    costs=[('supervision',count-184,usd-Decimal('11.1039816'))]
    costs.extend((f'helper-{i}',*charges(sid)) for i,sid in enumerate(dict.fromkeys(helpers),1))
    rows=[row(p.parent) for p in sorted(RESULTS.glob('*/plan.json'))]
    for r in rows:
        if not r['settled']:raise ValueError('stop: incomplete accounting')
        costs.append((r['arm']+'-'+r['task'],r['requests'],Decimal(str(r['known_usd']))))
    total=sum(c[2] for c in costs)
    print('USD',total,'remaining',10-total,flush=True)
    if save:
        for r in rows:
            files=inputs(r['arm'],r['task'])
            if digest(json.dumps({k:digest(v) for k,v in files.items()},sort_keys=True).encode())!=r['inputs']:
                raise ValueError('input drift')
        with (REPORT/'merge-cost.csv').open('w',newline='') as f:
            w=csv.writer(f);w.writerow(['source','requests_or_messages','usd']);w.writerows(costs);w.writerow(['total','',total])
        with (REPORT/'merge-trials.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    return 10-total


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--helpers',nargs='+',required=True)
    parser.add_argument('--live',nargs='+',default=[])
    parser.add_argument('--save',action='store_true')
    args=parser.parse_args()
    balance=reconcile(args.helpers,args.save)
    for spec in args.live:
        arm,task=spec.split(':')
        if arm not in ['00',BASE,*[BASE+'.'+str(i) for i in range(1,9)]] or task not in list('CDEFGHIJKLMNOPQ'):
            raise ValueError('invalid selection')
        if arm=='00' and (PRIVATE/f'00-{task}').exists():raise ValueError('reuse baseline')
        if balance<Decimal('1.50')+Decimal('0.55' if task in 'DE' else '1.25'):raise SystemExit('reserve reached')
        run(arm,task,True,results=RESULTS)
        balance=reconcile(args.helpers)
