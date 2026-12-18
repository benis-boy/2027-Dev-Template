"""No model calls. Check the follow-up against the original .2 trial records."""
import csv
import json
import unittest

from design_series import ORDER, RESEARCH, design_inputs, fingerprint, pilot, trial


class Projection(unittest.TestCase):
    def test_same_application_and_historical_inputs(self):
        with (RESEARCH / 'merge-trials.csv').open(newline='') as f:
            refs = {r['task']: r for r in csv.DictReader(f) if r['arm'] == 'Merge-04-07.2'}
        self.assertEqual(list(refs), list(ORDER))
        for task in ORDER:
            with self.subTest(task=task):
                old = trial.inputs('Merge-04-07.2', task)
                self.assertEqual(fingerprint(old), refs[task]['inputs'])
                new = design_inputs.inputs(task)
                def application(files):
                    return {k: v for k, v in files.items() if not k.startswith('.opencode/')}
                self.assertEqual(application(old), application(new))
                self.assertNotIn('AGENTS.md', new)
                self.assertEqual('package.json' in new, task == 'Q')
                self.assertFalse(any(k.startswith('.opencode/plugins/') for k in new))

    def test_no_old_lead_or_role_wildcard(self):
        files = design_inputs.inputs('E')
        config = json.loads(files[pilot.CONFIG])
        self.assertEqual(config['default_agent'], 'design')
        self.assertEqual(config['permissions'][0], {'action': '*', 'resource': '*', 'effect': 'deny'})
        roles = {k: v for k, v in files.items() if k.startswith('.opencode/agents/')}
        self.assertEqual(len(roles), 7)
        self.assertNotIn('.opencode/agents/orchestrator.md', roles)
        for path, raw in roles.items():
            header = raw.split(b'\n---', 1)[0]
            self.assertNotIn(b'action: "*"', header, path)
            self.assertNotIn(b'action: shell', header, path)
            if path.endswith('luna-worker.md'):
                self.assertNotIn(b'action: subagent', header)
        for filename, expected in design_inputs.GOAL_REFERENCES.items():
            self.assertEqual(files[f'{design_inputs.GOALS}/references/{filename}'], expected)
        with self.assertRaises(ValueError):
            design_inputs.inputs('A')


if __name__ == '__main__':
    unittest.main()
