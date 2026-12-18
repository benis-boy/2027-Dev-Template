"""Offline metrics; retain unknown rows, never infer overlap from dispatch counts."""
import csv, json, sys
from trial import PRIVATE, pilot


def row(folder):
    plan=json.loads((folder/'plan.json').read_bytes())
    trace=folder/'meter.jsonl'
    ledger=pilot.meter_evidence(trace)
    result=json.loads((folder/'result.json').read_bytes()) if (folder/'result.json').exists() else {}
    sessions=result.get('sessions',[])
    roles={s['id']:s['agent'] for s in sessions}
    parents={s['id']:s['parent'] for s in sessions}
    hierarchy=';'.join(f"{roles.get(s['parent'],'root')}>{s['agent']}" for s in sessions)
    complete=bool(ledger['ready'] and ledger['intact'] and ledger['calls'] and not ledger['observed_unsettled_calls']
                  and all(r['session_id'] in roles for r in ledger['requests'])
                  and sum(s['parent'] is None for s in sessions)==1
                  and all(not s['parent'] or any(t['child']==s['id'] for parent in sessions
                      if parent['id']==s['parent'] for t in parent['tools']) for s in sessions))
    intervals=[]
    if complete:
        admissions={}
        for line in trace.read_bytes().splitlines():
            event=json.loads(line)
            if event['event']=='admitted': admissions[event['id']]=event
            if event['event']=='settled':
                a=admissions[event['id']]; sid=a['session_id']
                if roles[sid]=='worker': intervals.append((sid,a['started_seconds'],event['ended_seconds']))
    # Union of intervals with >=2 simultaneous Worker requests, excluding idle gaps.
    times=sorted({t for _,a,b in intervals for t in (a,b)})
    overlap=sum(y-x for x,y in zip(times,times[1:]) if len({s for s,a,b in intervals if a<=x and b>=y})>=2)
    return dict(arm=plan['arm'],task=plan['task'],seconds=result.get('seconds'),cli_s=result.get('cli_seconds'),
                requests=ledger['calls'],exit=result.get('exit'),stops=';'.join(ledger['admission_rejections']),
                descendants=sum(bool(parents.get(r['session_id'])) for r in ledger['requests']) if complete else None,
                known_usd=ledger['known_usage_usd'],settled=complete,hierarchy=hierarchy,
                worker_overlap_s=round(overlap,3) if complete else None,inputs=plan['inputs'],runner=plan['runner'],
                prompt=plan.get('prompt'),runtime=plan.get('cli'),meter=plan.get('meter'))


if __name__=='__main__':
    rows=[row(f.parent) for f in sorted(PRIVATE.glob('*/plan.json'))]
    w=csv.DictWriter(sys.stdout,fieldnames=rows[0].keys(),lineterminator='\n')
    w.writeheader();w.writerows(rows)
    print('Known subtotal:',round(sum(r['known_usd'] for r in rows if r['known_usd'] is not None),9),file=sys.stderr)
    if not all(r['settled'] for r in rows): sys.exit('Coverage incomplete')
