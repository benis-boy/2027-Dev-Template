"""Offline behavior checks for the staging boundary."""

import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from stage_inputs import CONFIG, CONTROL_ROOT, main, stage_inputs


def write(root, relative, data):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def tree(root):
    return {path.relative_to(root).as_posix(): path.read_bytes()
             for path in root.rglob('*') if path.is_file()}


def failed_cli(test, entry, project, *args):
    out, err = io.StringIO(), io.StringIO()
    with (patch(f'{entry.__module__}.PROJECT', project),
          patch.object(sys, 'argv', [entry.__module__, *map(str, args)]),
          redirect_stdout(out), redirect_stderr(err), test.assertRaises(SystemExit) as failure):
        entry()
    test.assertEqual(failure.exception.code, 1, err.getvalue())
    test.assertEqual(out.getvalue(), '')  # no success path or fingerprint
    return err.getvalue()


class StagingTest(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(temp).resolve()
        self.repo = self.root / 'repo'
        self.project = self.repo / 'project'
        self.archive = self.project / 'experiments/fixture'
        self.app = self.archive / 'homepage'
        self.control_root = self.project / CONTROL_ROOT
        self.destination = self.root / 'staged'
        self.app_files = {
            'package.json': b'{}\r\n',
            'public/image.bin': bytes(range(256)),
            'tests/app.test.ts': b'app-owned test, not benchmark evaluator',
        }
        self.control = {
            CONFIG: b'{"default_agent":"design"}\r\n',
            '.opencode/agents/design.md': b'Pinned Design\n',
            '.opencode/agents/worker.md': b'Pinned worker\n',
        }
        self.app_map = {path: digest(data) for path, data in self.app_files.items()}
        self.write_app_manifest()
        for root, files in ((self.app, self.app_files), (self.control_root, self.control)):
            for path, data in files.items():
                write(root, path, data)
        write(self.project, 'experiments/orchestrator/control.sha256', ''.join(
            f'{digest(self.control[path])}  {path}\n' for path in sorted(self.control)
        ).encode('ascii'))
        write(self.repo, '.git', b'gitdir: fixture')

    def write_app_manifest(self):
        write(self.archive, 'baseline.json', json.dumps({
            'source': 'not required or copied', 'source_commit': 'not a copy source',
            'files': self.app_map,
        }).encode())

    def assert_rejected(self, message):
        with self.assertRaisesRegex(ValueError, message):
            stage_inputs(self.project, self.destination)
        self.assertFalse(os.path.lexists(self.destination))

    def test_isolated_byte_exact_layout(self):
        for root, paths in (
            (self.archive, ['tasks/prompt.txt', 'judge.py', 'setups/old/AGENTS.md',
                            'runs/old/result.json', '__pycache__/snapshot.pyc']),
            (self.project, ['AGENTS.md', 'docs/goal.md', CONFIG, '.opencode/agents/design.md',
                            '.opencode/agents/orchestrator.md', '.opencode/skills/example/SKILL.md',
                            '.opencode/commands/example.md', '.env']),
        ):
            for path in paths:
                write(root, path, b'not part of either capture')
        before = tree(self.project)

        self.assertEqual(stage_inputs(self.project, self.destination), self.destination)
        self.assertEqual({path.name for path in self.destination.iterdir()}, {'app', 'control-assets'})
        self.assertEqual(tree(self.destination / 'app'), self.app_files)
        self.assertEqual(tree(self.destination / 'control-assets'), self.control)
        write(self.destination / 'app', 'package.json', b'a trial edit')
        write(self.destination / 'control-assets', '.opencode/agents/design.md', b'an overlay edit')
        self.assertEqual(tree(self.project), before)

    def test_rejects_app_byte_tamper(self):
        write(self.app, 'package.json', b'{}\n')
        self.assert_rejected('app SHA-256 mismatch')

    def test_rejects_control_byte_tamper(self):
        path = '.opencode/agents/design.md'
        write(self.project, path, self.control[path])
        write(self.control_root, path, b'Tampered Design')
        self.assert_rejected('control SHA-256 mismatch')

    def test_rejects_missing_control_even_with_matching_live_bytes(self):
        for path, data in self.control.items():
            write(self.project, path, data)
        self.control_root.rename(self.root / 'removed-control')
        with self.assertRaises(FileNotFoundError):
            stage_inputs(self.project, self.destination)
        self.assertFalse(os.path.lexists(self.destination))

    def test_rejects_linked_control_root_even_with_matching_bytes(self):
        target = self.root / 'redirected-control'
        self.control_root.rename(target)
        if os.name == 'nt':
            subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(self.control_root), str(target)],
                           check=True, capture_output=True, timeout=10)
        else:
            self.control_root.symlink_to(target, target_is_directory=True)
        self.assert_rejected('control agent directory: unexpected file kind or link')

    def test_rejects_extra_unlisted_app_file(self):
        write(self.app, 'node_modules/extra.js', b'unlisted')
        self.assert_rejected('app file set')

    def test_rejects_missing_app_file(self):
        (self.app / 'public/image.bin').unlink()
        self.assert_rejected('app file set')

    def test_rejects_extra_control_role(self):
        write(self.control_root, '.opencode/agents/unpinned.md', b'added role')
        self.assert_rejected('control file set')

    def test_rejects_extra_control_config(self):
        write(self.control_root, '.opencode/opencode.jsonc', b'{}')
        self.assert_rejected('control file set')

    def test_rejects_traversal_in_archived_manifest(self):
        self.app_map['../judge.py'] = digest(b'judge')
        self.write_app_manifest()
        self.assert_rejected('unsafe manifest path')

    def test_rejects_case_insensitive_manifest_collisions(self):
        # Put the collisions only in manifests: some filesystems cannot
        # represent both spellings, and rejection must precede inventory matching.
        original_app_map = self.app_map.copy()
        for path in ('public/IMAGE.bin', 'Public/other.bin'):
            with self.subTest(manifest='app', path=path):
                self.app_map = {**original_app_map, path: digest(b'collision')}
                self.write_app_manifest()
                self.assert_rejected('app: colliding manifest paths')
        self.app_map = original_app_map
        self.write_app_manifest()

        with self.subTest(manifest='control'):
            control_pin = self.project / 'experiments/orchestrator/control.sha256'
            with control_pin.open('a', encoding='ascii') as stream:
                stream.write(f'{digest(b"collision")}  .opencode/agents/DESIGN.md\n')
            self.assert_rejected('control: colliding manifest paths')

    def test_rejects_generated_output_even_if_manifested(self):
        path, data = 'node_modules/generated.js', b'generated'
        write(self.app, path, data)
        self.app_map[path] = digest(data)
        self.write_app_manifest()
        self.assert_rejected('excluded input')

    def test_rejects_destination_even_in_parent_git_worktree(self):
        self.destination = self.repo / 'sibling'
        self.assert_rejected('outside the working repository')

    def test_rejects_unsafe_windows_destination_spellings(self):
        destinations = [self.root / name for name in ('NUL.txt', 'staged.', 'staged ')]
        if os.name == 'nt':
            destinations.append(Path(r'\\example.invalid\staging\candidate'))
        before = set(self.root.iterdir())
        for destination in destinations:
            with self.subTest(destination=str(destination)):
                # Never probe a device or network path, even if staging regresses.
                with patch.object(Path, 'lstat', side_effect=AssertionError('unexpected path probe')):
                    with self.assertRaisesRegex(ValueError, 'destination must be a safe absolute local path'):
                        stage_inputs(self.project, destination)
                self.assertEqual(set(self.root.iterdir()), before)

    def test_leaves_existing_destination_untouched(self):
        write(self.destination, 'keep', b'pre-existing')
        with self.assertRaisesRegex(ValueError, 'already exists'):
            stage_inputs(self.project, self.destination)
        self.assertEqual(tree(self.destination), {'keep': b'pre-existing'})

    def test_rejects_destination_parent_link_and_source_directory_link(self):
        actual = self.root / 'link-target'
        actual.mkdir()
        link = self.root / 'alias'
        if os.name == 'nt':
            subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(link), str(actual)],
                           check=True, capture_output=True)
        else:
            link.symlink_to(actual, target_is_directory=True)
        dest = self.destination
        self.destination = link / 'staged'
        self.assert_rejected('destination parent: unexpected file kind or link')
        self.assertEqual(list(actual.iterdir()), [])
        link.rename(self.app / 'unexpected-directory-link')
        self.destination = dest
        self.assert_rejected('app entry: unexpected file kind or link')

    def test_failed_write_leaves_partial_output_and_refuses_reuse(self):
        safe = write(self.root, 'keep', b'neighbor')
        original_open = Path.open

        def fail_control_write(path, mode='r', *args, **kwargs):
            if mode == 'xb' and (self.destination / 'control-assets') in path.parents:
                self.assertTrue((self.destination / 'app/package.json').is_file())
                raise OSError('fixture write failure')
            return original_open(path, mode, *args, **kwargs)

        before = tree(self.project)
        with patch.object(Path, 'open', fail_control_write):
            err = failed_cli(self, main, self.project, self.destination)
        self.assertIn(f'potentially incomplete output at "{self.destination}"', err)
        partial = {f'app/{path}': data for path, data in self.app_files.items()}
        self.assertEqual(tree(self.destination), partial)
        self.assertIn('already exists', failed_cli(self, main, self.project, self.destination))
        self.assertEqual(tree(self.destination), partial)
        self.assertEqual(safe.read_bytes(), b'neighbor')
        self.assertEqual(tree(self.project), before)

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
            err = failed_cli(self, main, self.project, self.destination)
        self.assertIn('potentially incomplete output', err)
        self.assertEqual(tree(self.destination), {'keep': b'foreign data'})


if __name__ == '__main__':
    unittest.main()
