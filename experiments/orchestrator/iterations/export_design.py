"""Write the public telemetry subset from a complete private Design series once."""
import csv
import json
import sys

from design_series import ORDER, RESULTS, digest, p, row

FIELDS = ('arm task seconds cli_s requests exit stops descendants known_usd settled hierarchy '
          'inputs runner prompt runtime meter').split()
PLAN_SHA = 'ac592776e9c4039f2676a6b57c13fe24885308c715e0704098a4cba7cc8c2e6e'


def summaries():
    schedule = json.loads((RESULTS / 'schedule.json').read_bytes())
    p.require(digest(json.dumps(schedule, sort_keys=True).encode()) == PLAN_SHA, 'schedule drift')
    for task in ORDER:
        folder = RESULTS / f'design-{task}'
        plan = json.loads((folder / 'plan.json').read_bytes())
        p.require(plan == schedule[task], 'attempt differs from schedule')
        data = row(folder)
        p.require(data['settled'] and data['seconds'] is not None, 'incomplete record')
        yield {key: data[key] for key in FIELDS}


if __name__ == '__main__':
    records = list(summaries())
    with open(sys.argv[1], 'x', encoding='utf8', newline='') as target:
        writer = csv.DictWriter(target, fieldnames=FIELDS, lineterminator='\n')
        writer.writeheader()
        writer.writerows(records)
