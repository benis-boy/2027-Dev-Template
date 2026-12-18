"""Verify and stage offline inputs into DEST/app and DEST/control-assets.

Use a new absolute destination under an existing, disposable local parent.
This is input staging, not a harness activation step or a security sandbox.
"""

import argparse
import hashlib
import json
import os
import re
import stat
from pathlib import Path


PROJECT = Path(__file__).resolve().parents[2]
FIXTURE = 'experiments/fixture'
CONTROL_ROOT = 'experiments/orchestrator/control'
CONFIG = '.opencode/opencode.json'
AGENTS = '.opencode/agents'
SHA256 = re.compile(r'[0-9a-f]{64}')
RESERVED = re.compile(r'(?:con|prn|aux|nul|conin\$|conout\$|(?:com|lpt)[1-9¹²³])', re.I)
# Match the archive importer's generated/private and agent-asset exclusions.
APP_EXCLUDED = {
    '.git', 'node_modules', 'dist', 'dist-ssr', 'storybook-static', '.netlify',
    '.playwright-cli', '__pycache__', '.cache', '.ruff_cache', 'coverage',
    'secret.txt', '.npmrc', '.netrc', 'agents.md', 'opencode.json', 'opencode.jsonc',
    'skills-lock.json',
}
PRIVATE_SUFFIXES = ('.secret', '.pem', '.key', '.local', '.log', '_secret.txt',
                    '.webnovel.html', '_raw')


def safe_component(name):
    return (bool(name) and not re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
            and not name.endswith((' ', '.'))
            and not RESERVED.fullmatch(name.split('.')[0].rstrip(' ')))


def plain(path, kind, label):
    info = path.lstat()
    if (getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or not kind(info.st_mode)):
        raise ValueError(f'{label}: unexpected file kind or link')
    return info


def plain_directory_chain(path, label):
    for folder in (*reversed(path.parents), path):
        plain(folder, stat.S_ISDIR, label)


def checked_destination(project, destination):
    if (not destination.is_absolute() or destination.drive.startswith('\\\\')
            or len(destination.parts) < 2
            or not all(map(safe_component, destination.parts[1:]))):
        raise ValueError('destination must be a safe absolute local path')
    plain_directory_chain(destination.parent, 'destination parent')
    # Resolve existing parent spellings (including Windows short names) only
    # after checking the original chain for links and reparse points.
    parent = destination.parent.resolve(strict=True)
    if parent.is_relative_to(project) or any(
        os.path.lexists(folder / '.git') for folder in (parent, *parent.parents)
    ):
        raise ValueError('destination must be outside the working repository')
    destination = parent / destination.name
    if os.path.lexists(destination):
        raise ValueError('destination already exists')
    return destination


def unique_records(pairs):
    records = {}
    for key, value in pairs:
        if key in records:
            raise ValueError('duplicate manifest record')
        records[key] = value
    return records


def validate_records(records, label):
    if not isinstance(records, dict) or not records:
        raise ValueError(f'{label}: missing file map')
    spellings = {}
    for relative, digest in records.items():
        parts = relative.split('/')
        if not all(map(safe_component, parts)):
            raise ValueError(f'{label}: unsafe manifest path')
        if not isinstance(digest, str) or not SHA256.fullmatch(digest):
            raise ValueError(f'{label}: invalid SHA-256')
        for i in range(1, len(parts) + 1):
            prefix = '/'.join(parts[:i])
            if (spellings.setdefault(prefix.casefold(), prefix) != prefix
                    or (i < len(parts) and prefix in records)):
                raise ValueError(f'{label}: colliding manifest paths')
    return records


def control_records(project):
    # Pin only the original config and flat agent catalog. Manifest paths
    # are relative to the frozen control root, not the live project.
    manifest = project / 'experiments/orchestrator/control.sha256'
    plain_directory_chain(manifest.parent, 'control manifest parent')
    plain(manifest, stat.S_ISREG, 'control manifest')
    pairs = []
    for line in manifest.read_text(encoding='ascii').splitlines():
        digest, separator, relative = line.partition('  ')
        if not separator:
            raise ValueError('invalid control manifest line')
        pairs.append((relative, digest))
    records = validate_records(unique_records(pairs), 'control')
    root = project / CONTROL_ROOT
    plain_directory_chain(root / AGENTS, 'control agent directory')
    if {entry.name for entry in (root / '.opencode').iterdir()} != {'agents', 'opencode.json'}:
        raise ValueError('control file set does not match control.sha256')
    agents = list((root / AGENTS).iterdir())
    if any(agent.suffix != '.md' for agent in agents):
        raise ValueError('control agent directory contains an unexpected entry')
    actual = {CONFIG, *(agent.relative_to(root).as_posix() for agent in agents)}
    if records.keys() != actual:
        raise ValueError('control file set does not match control.sha256')
    return records


def app_records(archive):
    plain_directory_chain(archive, 'archive')
    manifest = archive / 'baseline.json'
    plain(manifest, stat.S_ISREG, 'archive manifest')
    data = json.loads(manifest.read_text(encoding='utf-8'), object_pairs_hook=unique_records)
    records = validate_records(data.get('files') if isinstance(data, dict) else None, 'app')
    for relative in records:
        parts = relative.lower().split('/')
        if (parts[0] in {'.opencode', 'book-data'} or parts[:2] == ['apps', 'simple-tts']
                or any(part in APP_EXCLUDED or part.startswith('.env')
                       or part.endswith(PRIVATE_SUFFIXES) for part in parts)):
            raise ValueError('app manifest includes an excluded input')
    return records


def inventory(root):
    plain(root, stat.S_ISDIR, 'app root')
    paths = set()
    pending = [root]
    while pending:
        for path in pending.pop().iterdir():
            info = plain(path, lambda mode: stat.S_ISDIR(mode) or stat.S_ISREG(mode), 'app entry')
            if stat.S_ISDIR(info.st_mode):
                pending.append(path)
            else:
                paths.add(path.relative_to(root).as_posix())
    return paths


def verified_bytes(root, records, label):
    # Hold the verified bytes of this small frozen fixture, so the data written
    # is exactly what was hashed and no unverified content is ever staged.
    result = {}
    for relative in sorted(records):
        path = root / relative
        plain(path, stat.S_ISREG, label)
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != records[relative]:
            raise ValueError(f'{label} SHA-256 mismatch')
        result[relative] = data
    return result


def verified_control(project):
    return verified_bytes(project / CONTROL_ROOT, control_records(project), 'control')


class IncompleteOutput(RuntimeError):
    """A failure after exclusive creation; no successful output was published."""


def write_new_tree(destination, files):
    """Write files exclusively; never remove a destination after failure."""
    destination.mkdir()
    try:
        plain(destination, stat.S_ISDIR, 'new destination')
        for relative, data in files:
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as stream:
                stream.write(data)
    except (OSError, ValueError, KeyboardInterrupt) as exc:
        # A path lookup after mkdir cannot prove that the path still names our
        # directory. Leave any output in place, even if it looks safe to remove.
        detail = getattr(exc, 'strerror', None) or type(exc).__name__
        raise IncompleteOutput(
            f'potentially incomplete output at "{destination}" ({detail}); '
            'inspect manually and use a new destination') from exc


def stage_inputs(project, destination):
    """Stage from the given project directory; return the new destination."""
    project = project.resolve(strict=True)
    destination = checked_destination(project, destination)
    archive = project / FIXTURE
    app_root = archive / 'homepage'
    control = verified_control(project)
    records = app_records(archive)
    if inventory(app_root) != records.keys():
        raise ValueError('app file set does not match the archived manifest')
    app = verified_bytes(app_root, records, 'app')

    write_new_tree(destination, ((f'{name}/{relative}', data)
                    for name, files in (('app', app), ('control-assets', control))
                    for relative, data in files.items()))
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path, help='new absolute disposable directory')
    args = parser.parse_args()
    try:
        destination = stage_inputs(PROJECT, args.destination)
    except OSError as exc:
        parser.exit(1, f'staging failed: filesystem error ({exc.strerror or type(exc).__name__})\n')
    except (UnicodeError, json.JSONDecodeError):
        parser.exit(1, 'staging failed: invalid manifest encoding or JSON\n')
    except (ValueError, IncompleteOutput) as exc:
        parser.exit(1, f'staging failed: {exc}\n')
    print(destination)


if __name__ == '__main__':
    main()
