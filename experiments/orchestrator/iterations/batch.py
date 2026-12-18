"""Supervised sequential development batch. Stop thresholds are not billing caps."""
import argparse
import os
from decimal import Decimal
from cost import charges
from report import row
from trial import ARMS, TASKS, PRIVATE, run


def balance(ids):
    sessions=sum(charges(s)[1] for s in dict.fromkeys(ids))
    records=[row(p.parent) for p in PRIVATE.glob('*/plan.json')]
    if any(not r['settled'] for r in records):
        raise ValueError('unreconciled trial; stop')
    trials=sum(Decimal(str(r['known_usd'])) for r in records)
    print('USD sessions',sessions,'trials',trials,'total',sessions+trials,flush=True)
    return Decimal(20)-sessions-trials


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--maintenance',nargs='+',required=True)
    parser.add_argument('--live',nargs='+',default=[])
    args=parser.parse_args()
    ids=[os.environ['OPENCODE_SESSION_ID'],*args.maintenance]
    remaining=balance(ids)
    for spec in args.live:
        arm,task=spec.split('-')
        if arm not in ARMS or task not in TASKS:
            raise ValueError('invalid case')
        if remaining < Decimal(3)+Decimal('0.55' if task in 'ABDE' else '1.25'):
            raise SystemExit('reserve reached')
        run(arm,task,True)
        remaining=balance(ids)
