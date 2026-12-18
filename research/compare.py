"""Recompute development comparisons from the public CSVs, without trial inputs."""
import csv
from decimal import Decimal
from pathlib import Path

DATA = Path(__file__).parent / 'orchestrator-iterations'
TASKS = 'DEFKLPQ'
ARMS = ('00', 'Merge-04-07', 'Merge-04-07.2')


def compare(tasks, arms, filenames):
    rows = {}
    for filename in filenames:
        with (DATA / filename).open(encoding='utf-8', newline='') as source:
            for row in csv.DictReader(source):
                key = row['arm'], row['task']
                if key[0] not in arms or key[1] not in tuple(tasks):
                    continue
                if key in rows or row['settled'] != 'True':
                    raise ValueError(f'Duplicate or unsettled attempt: {key}')
                rows[key] = row

    for task in tasks:
        for field in ('prompt', 'runtime', 'meter'):
            values = {rows[arm, task][field] for arm in arms}
            if len(values) != 1 or not all(values):
                raise ValueError(f'{task}: missing or mismatched {field}')

    for arm in arms:
        attempts = [rows[arm, task] for task in tasks]
        seconds = sum(Decimal(r['seconds']) for r in attempts)
        requests = sum(int(r['requests']) for r in attempts)
        cost = sum(Decimal(r['known_usd']) for r in attempts)
        runners = {r['runner'] for r in attempts}
        print(f'{tasks},{arm},{seconds:.3f},{requests},{cost:.6f},{len(runners)}')


def main():
    print('tasks,arm,seconds,requests,known_usd,runner_versions')
    compare(TASKS, ARMS, ('trials.csv', 'merge-trials.csv'))
    for tasks in ('FKLMPQ', 'DE', 'DEFKLMPQ', 'FKLMQ', 'FLM'):
        compare(tasks, ('design', 'Merge-04-07.2'), ('design-trials.csv', 'merge-trials.csv'))


if __name__ == '__main__':
    main()
