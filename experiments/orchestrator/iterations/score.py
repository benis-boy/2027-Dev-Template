"""Join manually reviewed gates to metered attempts, without exposing transcripts."""
import csv
from decimal import Decimal
import json
from catalog import HERE, ROOT, digest
from report import PRIVATE, row
from trial import inputs

DEST = ROOT / 'research/orchestrator-iterations'


def scored():
    with (DEST/'grades.csv').open(encoding='utf8') as f:
        grades=list(csv.DictReader(f))
    by_id={g['id']:g for g in grades}
    if len(by_id)!=len(grades):
        raise ValueError('duplicate grade')
    rows=[]
    assemblies={}
    for plan in sorted(PRIVATE.glob('*/plan.json')):
        folder=plan.parent
        metrics=row(folder)
        if not metrics['settled']:
            raise ValueError('incomplete '+folder.name)
        arm,task=metrics['arm'],metrics['task']
        key=(arm,task in ('A','B'))
        if key not in assemblies:
            snapshot=inputs(arm,task)
            assemblies[key]=digest(json.dumps({k:digest(v) for k,v in snapshot.items()},sort_keys=True).encode())
        if assemblies[key]!=metrics['inputs'] or digest((HERE/'prompts'/f'{task}.txt').read_text(encoding='utf8').strip().encode())!=metrics['prompt']:
            raise ValueError('input drift '+folder.name)
        grade=by_id.pop(folder.name)
        result=json.loads((folder/'result.json').read_bytes())
        patches={k:digest((folder/'candidate'/k).read_bytes()) for k in result['changes']
                 if k.startswith('src/') and (folder/'candidate'/k).is_file()}
        rows.append(metrics|grade|dict(changes=';'.join(result['changes']),
                                      candidate=digest(json.dumps(patches,sort_keys=True).encode()) if patches else '',
                                      trace=digest((folder/'meter.jsonl').read_bytes())))
    if by_id:
        raise ValueError('grade without attempt')
    return rows


def summarize(rows):
    for arm in sorted({r['arm'] for r in rows}):
        if arm=='00':continue
        ids={r['task'] for r in rows if r['arm']==arm} & {r['task'] for r in rows if r['arm']=='00'}
        for who in ['00',arm]:
            paired=[r for r in rows if r['arm']==who and r['task'] in ids]
            print(who,''.join(sorted(ids)),sum(r['outcome']=='accepted' for r in paired),
                  round(sum(r['seconds'] for r in paired),3),sum(r['requests'] for r in paired),
                  sum(Decimal(str(r['known_usd'])) for r in paired))


def ledger(rows):
    entries=[]
    for arm in sorted({r['arm'] for r in rows}):
        attempts=[r for r in rows if r['arm']==arm]
        for child in [False,True]:
            requests=[]
            for r in attempts:
                result=json.loads((PRIVATE/r['id']/'result.json').read_bytes())
                children={s['id'] for s in result['sessions'] if s['parent']}
                requests.extend(q for q in result['ledger']['requests'] if (q['session_id'] in children)==child)
            entries.append([arm+('-children' if child else '-lead'),len(requests),
                            sum(Decimal(str(q['usage_usd'])) for q in requests),'native plugin'])
    if sum(e[2] for e in entries)!=sum(Decimal(str(r['known_usd'])) for r in rows):
        raise ValueError('trace / result mismatch')
    with (DEST/'sessions.csv').open() as f:
        entries.extend([label,int(count),Decimal(amount),note] for label,count,amount,note in list(csv.reader(f))[1:])
    with (DEST/'ledger.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['category','requests_or_assistant_messages','metered_usd','source'])
        w.writerows(entries)
        total=sum(e[2] for e in entries)
        w.writerow(['total','',total,'through supervision checkpoint'])
        w.writerow(['unallocated','',Decimal(20)-total,'before final response and provider reconciliation'])
        print('Total USD',total)


if __name__=='__main__':
    rows=scored()
    with (DEST/'trials.csv').open('w',encoding='utf8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys())
        writer.writeheader();writer.writerows(rows)
    summarize(rows)
    ledger(rows)
