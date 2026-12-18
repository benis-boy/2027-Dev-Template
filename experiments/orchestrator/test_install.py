"""Offline installer contract tests; no OpenCode process is started."""

import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from install import PROJECT, install, main


EXPERIMENT = PROJECT / 'experiments/orchestrator'
SCRIPT = EXPERIMENT / 'install.py'
CONFIG = '.opencode/opencode.json'
PLAYWRIGHT = '.opencode/skills/playwright-cli'


class InstallTest(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory(dir=os.environ.get('TMPDIR')))
        self.root = Path(temp).resolve()
        self.project = self.root / 'ordinary project'
        self.project.mkdir()
        (self.project / '.git').mkdir()
        self.guidance = self.project / 'AGENTS.md'
        self.guidance.write_bytes(b'Existing project instructions\r\n')
        self.before = {'.git', 'AGENTS.md'}

    def cli(self, project, *flags):
        return subprocess.run([sys.executable, str(SCRIPT), str(project), *flags], cwd=self.root,
                              text=True, capture_output=True, timeout=30)

    def test_preview_and_apply_exact_portable_payload(self):
        preview = self.cli(self.project)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertEqual({path.name for path in self.project.iterdir()}, self.before)

        result = self.cli(self.project, '--apply')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, preview.stdout.replace('dry-run ', 'installed ', 1))
        self.assertEqual({path.name for path in self.project.iterdir()}, self.before | {'.opencode'})
        self.assertEqual(self.guidance.read_bytes(), b'Existing project instructions\r\n')

        playwright_setup = PROJECT / 'experiments/fixture/setups/homepage'
        sources = {
            **{f'.opencode/agents/{name}.md': EXPERIMENT / f'treatment/.opencode/agents/{name}.md'
               for name in ('orchestrator', 'scout', 'worker', 'verifier')},
            '.opencode/skills/goal-alignment/SKILL.md': EXPERIMENT / 'treatment/.opencode/skills/goal-alignment/SKILL.md',
            **{f'.opencode/skills/logic-instruction/{name}': EXPERIMENT / 'shared' / f'.opencode/skills/logic-instruction/{name}'
               for name in ('SKILL.md', 'references/scenarios.md')},
            **{f'{PLAYWRIGHT}/{name}': playwright_setup / PLAYWRIGHT / name for name in (
                'SKILL.md', 'references/element-attributes.md', 'references/playwright-tests.md',
                'references/pr-attachments.md', 'references/request-mocking.md', 'references/running-code.md',
                'references/session-management.md', 'references/storage-state.md', 'references/test-generation.md',
                'references/tracing.md', 'references/video-recording.md',
            )},
        }
        files = {path.relative_to(self.project).as_posix(): path.read_bytes()
                 for path in (self.project / '.opencode').rglob('*') if path.is_file()}
        self.assertEqual(files.keys(), sources.keys() | {CONFIG})
        for path, source in sources.items():
            self.assertEqual(files[path], source.read_bytes(), path)
        self.assertEqual(json.loads(files[CONFIG]), {
            '$schema': 'https://opencode.ai/config.json',
            'default_agent': 'orchestrator',
            'experimental': {'subagent_depth': 2},
            'permissions': [{'action': 'skill', 'resource': '*', 'effect': 'deny'}],
        })
        records = [f'{hashlib.sha256(data).hexdigest()}  {path}' for path, data in sorted(files.items())]
        fingerprint = hashlib.sha256(('\n'.join(records) + '\n').encode('utf-8')).hexdigest()
        self.assertEqual(result.stdout.splitlines()[:1 + len(records)], [f'installed {fingerprint}', *records])
        self.assertIn('OpenCode was not run', result.stdout)
        self.assertIn('browser_cli and browser setup are not', result.stdout)

    def test_rejects_occupied_projects_without_writes(self):
        for name in ('.opencode', 'opencode.json', 'OpenCode.JSONC'):
            with self.subTest(entry=name):
                entry = self.project / name
                if name == '.opencode':
                    entry.mkdir()
                    sentinel = entry / 'keep'
                else:
                    sentinel = entry
                sentinel.write_bytes(b'must not change')
                # Both preview and apply reject a collision before any writes.
                for flags in ([], ['--apply']):
                    result = self.cli(self.project, *flags)
                    self.assertEqual(result.returncode, 1)
                    self.assertIn('already has an OpenCode entry', result.stderr)
                    self.assertEqual(result.stdout, '')
                    self.assertEqual({path.name for path in self.project.iterdir()}, self.before | {name})
                    self.assertEqual(sentinel.read_bytes(), b'must not change')
                sentinel.unlink()
                if name == '.opencode':
                    entry.rmdir()

    def test_rejects_invalid_and_checkout_related_targets(self):
        not_a_dir = self.root / 'file'
        not_a_dir.write_text('untouched', encoding='utf-8')
        absent = self.root / 'absent'
        for target, message in (
            (Path(self.project.name), 'safe absolute local path'),
            (absent, 'filesystem error'),
            (not_a_dir, 'unexpected file kind or link'),
            *((path, 'must not be the source checkout') for path in (PROJECT, PROJECT.parent, EXPERIMENT)),
        ):
            with self.subTest(target=target):
                # Preview for checkout paths; never risk writing a real checkout in this test.
                result = self.cli(target)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, '')
                self.assertIn(message, result.stderr)
        self.assertFalse(absent.exists())
        self.assertEqual(not_a_dir.read_text(encoding='utf-8'), 'untouched')

    def test_refuses_link_in_project_chain(self):
        real = self.root / 'actual'
        real.mkdir()
        (real / 'nested').mkdir()
        link = self.root / 'link'
        if os.name == 'nt':
            subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(link), str(real)],
                           check=True, capture_output=True, timeout=30)
        else:
            link.symlink_to(real, target_is_directory=True)
        for target in (link, link / 'nested'):
            with self.subTest(target=target):
                result = self.cli(target, '--apply')
                self.assertEqual(result.returncode, 1)
                self.assertIn('unexpected file kind or link', result.stderr)
        self.assertEqual(list((real / 'nested').iterdir()), [])
        self.assertEqual(list(real.iterdir()), [real / 'nested'])

    def test_missing_source_fails_before_creating_output(self):
        source = self.root / 'empty source fixture'
        source.mkdir()
        with self.assertRaises(FileNotFoundError):
            install(source, self.project, apply=True)
        self.assertEqual({path.name for path in self.project.iterdir()}, self.before)

    def test_incomplete_staging_never_claims_success_or_rolls_back(self):
        real_open = Path.open
        output = self.project / '.opencode'

        def fail_during_assets(path, mode='r', *args, **kwargs):
            if path == output / 'agents/scout.md' and mode == 'xb':
                raise OSError('injected staging failure')
            return real_open(path, mode, *args, **kwargs)

        out, err = io.StringIO(), io.StringIO()
        with (patch.object(Path, 'open', fail_during_assets),
              patch.object(sys, 'argv', [str(SCRIPT), str(self.project), '--apply']),
              redirect_stdout(out), redirect_stderr(err), self.assertRaises(SystemExit) as caught):
            main()
        self.assertEqual(caught.exception.code, 1)
        self.assertEqual(out.getvalue(), '')
        self.assertIn(f'potentially incomplete output at "{output}"', err.getvalue())
        self.assertTrue((output / 'agents/orchestrator.md').is_file())
        self.assertFalse((self.project / CONFIG).exists())
        self.assertEqual(self.guidance.read_bytes(), b'Existing project instructions\r\n')
        self.assertIn('already has an OpenCode entry', self.cli(self.project, '--apply').stderr)


if __name__ == '__main__':
    unittest.main()
