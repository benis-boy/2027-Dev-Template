"""Offline assembly contract checks; no trial runtime or browser execution."""

import difflib
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assemble_arm import (
    PROJECT, SHARED_SOURCES, TREATMENT_SOURCES, assemble_arm, main, replace_design_lines,
)
from stage_inputs import CONTROL_ROOT
from test_stage_inputs import digest, failed_cli, tree, write


SCRIPT = PROJECT / 'experiments/orchestrator/assemble_arm.py'
PORTABILITY = 'experiments/orchestrator/design-portability.patch'
CONFIG = '.opencode/opencode.json'
ARCHIVE = 'experiments/fixture'
SETUP = f'{ARCHIVE}/setups/homepage'
DESIGN_ROLES = ('design', 'agent-maintainer', 'frontend-tester', 'heavy-subagent',
                'luna-reviewer', 'luna-scout', 'luna-worker')
CHALLENGER_ROLES = ('orchestrator', 'scout', 'worker', 'verifier')
GOALS = '.opencode/skills/goal-oriented-design'
PLAYWRIGHT = '.opencode/skills/playwright-cli'
LOGIC = '.opencode/skills/logic-instruction'


def disposable(test):
    local = os.environ.get('LOCALAPPDATA')
    approved = Path(local) / 'Temp/opencode' if local else None
    temp = test.enterContext(tempfile.TemporaryDirectory(
        dir=approved if approved and approved.is_dir() else None))
    return Path(temp).resolve()


def sha_file(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def hashes(root):
    return {path.relative_to(root).as_posix(): sha_file(path)
            for path in root.rglob('*') if path.is_file()}


def roles(names):
    return {f'.opencode/agents/{name}.md' for name in names}


class RealArmsTest(unittest.TestCase):
    def cli(self, arm, destination, *extra):
        return subprocess.run([sys.executable, str(SCRIPT), arm, str(destination), *extra],
                              cwd=destination.parent, capture_output=True, text=True, timeout=60)

    def fingerprint(self, arm, destination, *extra, label=None):
        result = self.cli(arm, destination, *extra)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, '')
        self.assertRegex(result.stdout, rf'\A{label or arm} [0-9a-f]{{64}}\n\Z')
        return result.stdout.split()[1]

    def test_exact_real_inputs_and_only_intended_differences(self):
        root = disposable(self)
        design, challenger, raw = root / 'design', root / 'orchestrator', root / 'raw'
        design_sha = self.fingerprint('design', design)
        challenge_sha = self.fingerprint('orchestrator', challenger)
        raw_sha = self.fingerprint('design', raw, '--raw-design', label='design-raw')
        self.assertEqual(len({design_sha, challenge_sha, raw_sha}), 3)
        self.assertEqual(design_sha, self.fingerprint('design', root / 'repeat'))

        app = json.loads((PROJECT / ARCHIVE / 'baseline.json').read_bytes())['files']
        self.assertIn('scripts/playwright-cli.cjs', app)  # archived plugin's product dependency
        archived_playwright = PROJECT / SETUP / PLAYWRIGHT
        legacy_goals = PROJECT / 'experiments/orchestrator/legacy-sources/goal-oriented-design'
        self.assertEqual(len(list((archived_playwright / 'references').glob('*.md'))), 10)
        shared = {
            'AGENTS.md': PROJECT / 'experiments/orchestrator/shared/AGENTS.md',
            '.opencode/plugins/browser-cli/index.ts': PROJECT / ARCHIVE / 'setups/browser-cli/index.ts',
            f'{LOGIC}/SKILL.md': PROJECT / 'experiments/orchestrator/shared' / LOGIC / 'SKILL.md',
            f'{LOGIC}/references/scenarios.md': PROJECT / 'experiments/orchestrator/shared' / LOGIC / 'references/scenarios.md',
            f'{GOALS}/SKILL.md': legacy_goals / 'SKILL.md',
            f'{GOALS}/references/index.md': legacy_goals / 'references/index.md',
            f'{GOALS}/references/goal-tree.md': PROJECT / SETUP / GOALS / 'references/goal-tree.md',
            f'{GOALS}/references/e2e-proof.md': PROJECT / SETUP / GOALS / 'references/e2e-proof.md',
            f'{PLAYWRIGHT}/SKILL.md': archived_playwright / 'SKILL.md',
            **{f'{PLAYWRIGHT}/references/{path.name}': path
               for path in (archived_playwright / 'references').glob('*.md')},
        }
        common = {**app, **{path: sha_file(source) for path, source in shared.items()}}
        for path, source in shared.items():
            self.assertEqual((design / path).read_bytes(), source.read_bytes(), path)
            self.assertEqual((challenger / path).read_bytes(), source.read_bytes(), path)
        design_config = (PROJECT / CONTROL_ROOT / CONFIG).read_bytes()
        challenge_config = (challenger / CONFIG).read_bytes()
        expected_config = json.loads(design_config)
        self.assertEqual(expected_config['default_agent'], 'design')
        self.assertEqual(expected_config['model'], 'github-copilot/gpt-6.2-sol')
        self.assertNotIn('experimental', expected_config)
        self.assertEqual((raw / CONFIG).read_bytes(), design_config)
        self.assertEqual((design / CONFIG).read_bytes(), design_config)
        expected_config['default_agent'] = 'orchestrator'
        expected_config['experimental'] = {'subagent_depth': 2}
        expected_config['permissions'].append({'action': 'skill', 'resource': '*', 'effect': 'deny'})
        self.assertEqual(json.loads(challenge_config), expected_config)

        raw_pin = {}
        for line in (PROJECT / 'experiments/orchestrator/control.sha256').read_text(encoding='ascii').splitlines():
            value, path = line.split('  ')
            raw_pin[path] = value
        self.assertEqual(raw_pin.keys(), roles(DESIGN_ROLES) | {CONFIG})
        adapted_roles = {}
        actual_patch = bytearray()
        for path in sorted(roles(DESIGN_ROLES)):
            raw_bytes = (raw / path).read_bytes()
            adapted_bytes = (design / path).read_bytes()
            self.assertEqual(raw_bytes, (PROJECT / CONTROL_ROOT / path).read_bytes())
            adapted_roles[path] = digest(adapted_bytes)
            if adapted_bytes != raw_bytes:
                # Derive a zero-context diff from the two actual byte streams,
                # independent of the production parser. CRLF drift is visible.
                before, after = f'a/{path}'.encode(), f'b/{path}'.encode()
                actual_patch.extend(b'diff --git ' + before + b' ' + after + b'\n')
                actual_patch.extend(b''.join(difflib.diff_bytes(
                    difflib.unified_diff, raw_bytes.splitlines(keepends=True),
                    adapted_bytes.splitlines(keepends=True), before, after, n=0,
                )))
        self.assertEqual(bytes(actual_patch), (PROJECT / PORTABILITY).read_bytes())

        treatment_root = PROJECT / 'experiments/orchestrator/treatment'
        for destination, expected_sha, expected in (
            (design, design_sha, {**common, CONFIG: raw_pin[CONFIG], **adapted_roles}),
            (raw, raw_sha, {**common, **raw_pin}),
            (challenger, challenge_sha, {**common, CONFIG: digest(challenge_config),
                                        **{path: sha_file(treatment_root / path) for path in (
                                            roles(CHALLENGER_ROLES) | {'.opencode/skills/goal-alignment/SKILL.md'}
                                        )}}),
        ):
            actual = hashes(destination)
            # Compare the entire tree, not a filter hiding unexpected output.
            self.assertEqual(actual, expected)
            directories = {parent.as_posix() for path in expected for parent in Path(path).parents
                           if parent != Path('.')}
            self.assertEqual({path.relative_to(destination).as_posix()
                              for path in destination.rglob('*') if path.is_dir()}, directories)
            self.assertEqual(expected_sha, digest(''.join(f'{value}  {path}\n'
                                                           for path, value in sorted(actual.items())).encode('utf-8')))
            for link in ('README.md', 'package.json', 'docs/development-and-release.md'):
                self.assertIn(f']({link})', (destination / 'AGENTS.md').read_text(encoding='utf-8'))
                self.assertTrue((destination / link).is_file())

        for control, treatment, tier, skills in (
            ('design', 'orchestrator', 'gpt-6.2-sol', ('goal-alignment', 'logic-instruction')),
            ('luna-worker', 'worker', 'gpt-6.2-sol', ('goal-alignment', 'logic-instruction')),
            ('luna-scout', 'scout', 'gpt-6-luna', ('logic-instruction',)),
            ('luna-reviewer', 'verifier', 'gpt-6-luna', ('playwright-cli', 'logic-instruction')),
        ):
            for root, name in ((design, control), (challenger, treatment)):
                frontmatter = (root / f'.opencode/agents/{name}.md').read_text(encoding='utf-8').split('---', 2)[1]
                self.assertEqual(re.findall(r'^model: (.+)$', frontmatter, re.M), [f'github-copilot/{tier}'])
                if root == challenger:
                    # Check the canonical permission block in full before filtering by action.
                    blocks = re.findall(r'^permissions:\n((?: +[^\n]*\n)+)', frontmatter, re.M)
                    self.assertEqual(len(blocks), 1, name)
                    rule = r'  - action: ([^\n]+)\n    resource: ([^\n]+)\n    effect: (allow|deny|ask)\n'
                    self.assertRegex(blocks[0], rf'\A(?:{rule})+\Z')
                    rules = re.findall(rule, blocks[0])
                    self.assertEqual(
                        [(resource, effect) for action, resource, effect in rules if action == 'skill'],
                        [('"*"', 'deny'), *((skill, 'allow') for skill in skills)], name,
                    )
                    self.assertEqual(
                        [(resource, effect) for action, resource, effect in rules if action == 'browser_cli'],
                        [] if name == 'verifier' else [('"*"', 'deny')], name,
                    )

    def test_cli_rejects_a_task_argument(self):
        destination = disposable(self) / 'arm'
        result = self.cli('design', destination, 'not-a-task-option')
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, '')
        self.assertIn('unrecognized arguments', result.stderr)
        self.assertFalse(destination.exists())

    def test_cli_rejects_raw_flag_for_challenger(self):
        destination = disposable(self) / 'arm'
        result = self.cli('orchestrator', destination, '--raw-design')
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, '')
        self.assertIn('--raw-design is only valid for design', result.stderr)
        self.assertFalse(destination.exists())


class PortabilityValidationTest(unittest.TestCase):
    def setUp(self):
        self.control = {path: (PROJECT / CONTROL_ROOT / path).read_bytes() for path in roles(DESIGN_ROLES)}
        self.patch = (PROJECT / PORTABILITY).read_bytes()

    def test_rejects_escaping_wrong_and_duplicate_paths(self):
        for patch in (
            self.patch.replace(b'.opencode/agents/design.md', b'.opencode/agents/../design.md'),
            self.patch.replace(b'.opencode/agents/design.md', b'.opencode/agents/agent-maintainer.md'),
            self.patch + self.patch,
        ):
            with self.subTest(case=patch[:88]):
                with self.assertRaisesRegex(ValueError, 'unexpected or duplicate Design portability path'):
                    replace_design_lines(self.control, patch)

    def test_rejects_overlaps_frontmatter_and_structural_edits(self):
        for old, new, diagnostic in (
            (b'@@ -72 +72 @@', b'@@ -3 +3 @@', 'outside the role body'),
            (b'@@ -74 +74 @@', b'@@ -72 +72 @@', 'overlaps'),
            (b'@@ -72 +72 @@', b'@@ -72 +72,2 @@', 'unsupported Design portability hunk'),
            (b'+- Give workers', b' - Give workers', 'unsupported Design portability hunk content'),
            (b'@@ -72 +72 @@\n', b'@@ -72 +72 @@\r\n', 'malformed Design portability patch'),
        ):
            with self.subTest(new=new), self.assertRaisesRegex(ValueError, diagnostic):
                replace_design_lines(self.control, self.patch.replace(old, new, 1))

    def test_rejects_base_with_the_same_line_text_but_crlf(self):
        path = '.opencode/agents/design.md'
        lines = self.control[path].split(b'\n')
        self.assertFalse(lines[71].endswith(b'\r'))
        lines[71] += b'\r'
        with self.assertRaisesRegex(ValueError, 'does not match the exact LF base'):
            replace_design_lines({**self.control, path: b'\n'.join(lines)}, self.patch)


class AssemblySafetyTest(unittest.TestCase):
    def setUp(self):
        self.root = disposable(self)
        self.project = self.root / 'repo'
        write(self.project, '.git', b'fixture')
        self.destination = self.root / 'arm'
        self.app_root = self.project / ARCHIVE / 'homepage'
        self.app = {path: f'{path}\r\n'.encode() for path in (
            'README.md', 'package.json', 'docs/development-and-release.md', 'PUBLISHING.md',
            'index.html', 'src/main.tsx', 'public/asset', 'netlify/function.js',
        )}
        for path, data in self.app.items():
            write(self.app_root, path, data)
        self.pin_app()
        control = {CONFIG: b'{"default_agent" : "design", "description":"design"}\r\n',
                   '.opencode/agents/design.md': b'control'}
        self.control_root = self.project / CONTROL_ROOT
        for path, data in control.items():
            write(self.control_root, path, data)
        write(self.project, CONFIG, b'{"default_agent":"orchestrator"}')
        write(self.project, '.opencode/agents/orchestrator.md', b'live role')
        write(self.project, 'experiments/orchestrator/control.sha256', ''.join(
            f'{digest(data)}  {path}\n' for path, data in sorted(control.items())).encode('ascii'))
        for source in (*SHARED_SOURCES.values(), *TREATMENT_SOURCES.values()):
            write(self.project, source, source.encode())
        self.guidance = write(self.project, 'experiments/orchestrator/shared/AGENTS.md',
                              b'[Read me](README.md)\r\n')
        self.neighbor = write(self.root, 'neighbor', b'keep')

    def pin_app(self):
        write(self.project / ARCHIVE, 'baseline.json', json.dumps({
            'files': {path: digest(data) for path, data in self.app.items()},
        }).encode())

    def rejected(self, message, arm='orchestrator'):
        with self.assertRaisesRegex(ValueError, message):
            assemble_arm(self.project, arm, self.destination)
        self.assertFalse(os.path.lexists(self.destination))

    def test_rejects_in_repo_and_existing_destinations(self):
        external = self.destination
        self.destination = self.project / 'arm'
        self.rejected('outside the working repository')
        write(external, 'keep', b'pre-existing')
        with self.assertRaisesRegex(ValueError, 'already exists'):
            assemble_arm(self.project, 'design', external)
        self.assertEqual(tree(external), {'keep': b'pre-existing'})

    def test_rejects_linked_overlay_parent(self):
        parent = self.project / ARCHIVE / 'setups/browser-cli'
        original = self.root / 'redirected'
        parent.rename(original)
        if os.name == 'nt':
            subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(parent), str(original)],
                           check=True, capture_output=True, timeout=10)
        else:
            parent.symlink_to(original, target_is_directory=True)
        self.rejected('overlay source parent: unexpected file kind or link')

    def test_rejects_nonregular_overlay_file(self):
        self.guidance.unlink()
        self.guidance.mkdir()
        self.rejected('overlay source: unexpected file kind or link')

    def test_rejects_guidance_link_not_in_app(self):
        self.guidance.write_bytes(b'[Read me](../../judge.py)')
        self.rejected('shared guidance has a link outside the frozen app file set')

    def test_rejects_even_pinned_app_entry_at_guidance_path(self):
        self.app['aGeNtS.md'] = b'do not overwrite'
        write(self.app_root, 'aGeNtS.md', self.app['aGeNtS.md'])
        self.pin_app()
        self.rejected('app manifest includes an excluded input')
        self.assertEqual((self.app_root / 'aGeNtS.md').read_bytes(), b'do not overwrite')

    def test_challenger_rejects_unverified_config(self):
        write(self.control_root, CONFIG, b'{"default_agent":"orchestrator"}')
        self.rejected('control SHA-256 mismatch')

    def test_both_arms_reject_mapping_with_missing_pinned_config(self):
        path = self.control_root / CONFIG
        write(self.project, CONFIG, path.read_bytes())
        path.unlink()
        for arm in ('design', 'orchestrator'):
            with self.subTest(arm=arm):
                self.rejected('control file set', arm=arm)

    def test_adapted_design_rejects_unapproved_patch_but_raw_does_not_read_it(self):
        write(self.project, PORTABILITY, b'not the approved patch')
        self.rejected('Design portability patch SHA-256 mismatch', arm='design')
        assemble_arm(self.project, 'design', self.destination, raw_design=True)
        self.assertEqual((self.destination / CONFIG).read_bytes(), (self.control_root / CONFIG).read_bytes())

    def test_failed_write_leaves_partial_output_and_refuses_reuse(self):
        before = tree(self.project)
        original_open = Path.open

        def fail_write(path, mode='r', *args, **kwargs):
            if mode == 'xb' and path == self.destination / 'package.json':
                self.assertTrue((self.destination / CONFIG).is_file())
                raise OSError('fixture write failure')
            return original_open(path, mode, *args, **kwargs)

        with patch.object(Path, 'open', fail_write):
            err = failed_cli(self, main, self.project, 'orchestrator', self.destination)
        self.assertIn(f'potentially incomplete output at "{self.destination}"', err)
        partial = tree(self.destination)
        self.assertIn(CONFIG, partial)
        self.assertNotIn('package.json', partial)
        self.assertIn('already exists', failed_cli(self, main, self.project, 'orchestrator', self.destination))
        self.assertEqual(tree(self.destination), partial)
        self.assertEqual(self.neighbor.read_bytes(), b'keep')
        self.assertEqual(tree(self.project), before)

    def test_failed_exclusive_mkdir_does_not_claim_racing_destination(self):
        original_mkdir = Path.mkdir

        def race(path, *args, **kwargs):
            if path == self.destination:
                original_mkdir(path)
                (path / 'keep').write_bytes(b'other writer')
            return original_mkdir(path, *args, **kwargs)

        with patch.object(Path, 'mkdir', race):
            with self.assertRaises(FileExistsError):
                assemble_arm(self.project, 'orchestrator', self.destination)
        self.assertEqual(tree(self.destination), {'keep': b'other writer'})

    def test_creation_boundary_replacement_survives_write_failure(self):
        original_mkdir, original_open = Path.mkdir, Path.open

        def replace_at_creation(path, *args, **kwargs):
            original_mkdir(path, *args, **kwargs)
            if path == self.destination:
                path.rename(self.root / 'moved')
                original_mkdir(path)
                (path / 'keep').write_bytes(b'foreign data')

        def fail_write(path, mode='r', *args, **kwargs):
            if mode == 'xb' and self.destination in path.parents:
                raise OSError('fixture write failure')
            return original_open(path, mode, *args, **kwargs)

        with patch.object(Path, 'mkdir', replace_at_creation), patch.object(Path, 'open', fail_write):
            err = failed_cli(self, main, self.project, 'orchestrator', self.destination)
        self.assertIn('potentially incomplete output', err)
        self.assertEqual(tree(self.destination), {'keep': b'foreign data'})


if __name__ == '__main__':
    unittest.main()
