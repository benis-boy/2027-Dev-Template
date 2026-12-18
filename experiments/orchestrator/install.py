"""Preview or install the Orchestrator harness in a trusted external project.

Use an existing local project with no concurrent writers or running OpenCode
session watching it. This does not check inherited configuration or provision
OpenCode, providers, models, or browser tools.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

# Running this script, including a preview, must not write import caches.
if __name__ == '__main__':
    sys.dont_write_bytecode = True

from assemble_arm import (
    PLAYWRIGHT, PLAYWRIGHT_REFERENCES, SHARED_SOURCES, SKILLS, TREATMENT_SOURCES, read_overlay,
)
from stage_inputs import (
    CONFIG, PROJECT, IncompleteOutput, plain_directory_chain, safe_component, validate_records, write_new_tree,
)


PORTABLE_SHARED = (
    f'{SKILLS}/logic-instruction/SKILL.md',
    f'{SKILLS}/logic-instruction/references/scenarios.md',
    f'{PLAYWRIGHT}/SKILL.md',
    *(f'{PLAYWRIGHT}/references/{name}.md' for name in PLAYWRIGHT_REFERENCES),
)
COLLISIONS = {'.opencode', 'opencode.json', 'opencode.jsonc'}


def checked_project(source, destination):
    if (not destination.is_absolute() or destination.drive.startswith('\\\\')
            or not all(map(safe_component, destination.parts[1:]))):
        raise ValueError('project must be a safe absolute local path')
    plain_directory_chain(destination, 'project directory chain')
    # Resolve aliases only after checking the original chain for links.
    destination = destination.resolve(strict=True)
    if destination.is_relative_to(source) or source.is_relative_to(destination):
        raise ValueError('project must not be the source checkout, its ancestor, or its descendant')
    for entry in destination.iterdir():
        if entry.name.casefold() in COLLISIONS:
            raise ValueError(f'project already has an OpenCode entry: {entry.name}')
    return destination


def install(source, destination, *, apply=False):
    """Return the footprint and content fingerprint; write only on apply."""
    destination = checked_project(source.resolve(strict=True), destination)
    sources = {**TREATMENT_SOURCES, **{path: SHARED_SOURCES[path] for path in PORTABLE_SHARED}}
    files = read_overlay(source, sources)
    # Do not derive this from the benchmark config, which grants shell access.
    config = {
        '$schema': 'https://opencode.ai/config.json',
        'default_agent': 'orchestrator',
        'experimental': {'subagent_depth': 2},
        'permissions': [{'action': 'skill', 'resource': '*', 'effect': 'deny'}],
    }
    files[CONFIG] = (json.dumps(config, indent=2) + '\n').encode('utf-8')
    records = {path: hashlib.sha256(data).hexdigest() for path, data in sorted(files.items())}
    validate_records(records, 'install')
    manifest = ''.join(f'{digest}  {path}\n' for path, digest in records.items())

    if apply:
        # Exclusive mkdir/creation, no rollback of paths we cannot prove we own.
        # Write config last so it is not present during asset staging.
        order = [path for path in records if path != CONFIG] + [CONFIG]
        write_new_tree(destination / '.opencode',
                       ((path.removeprefix('.opencode/'), files[path]) for path in order))
    return manifest, hashlib.sha256(manifest.encode('utf-8')).hexdigest()


def main():
    parser = argparse.ArgumentParser(
        usage='python experiments/orchestrator/install.py ABS_PROJECT [--apply]',
        description=__doc__.splitlines()[0],
        epilog='Use a trusted local project with no concurrent writers or OpenCode watching it.',
    )
    parser.add_argument('project', metavar='ABS_PROJECT', type=Path,
                        help='existing external directory without .opencode or opencode.json(c)')
    parser.add_argument('--apply', action='store_true', help='write a new .opencode tree (default: preview only)')
    args = parser.parse_args()
    try:
        manifest, fingerprint = install(PROJECT, args.project, apply=args.apply)
    except OSError as exc:
        parser.exit(1, f'install failed: filesystem error ({exc.strerror or type(exc).__name__})\n')
    except (ValueError, IncompleteOutput) as exc:
        parser.exit(1, f'install failed: {exc}\n')
    print(f'{"installed" if args.apply else "dry-run"} {fingerprint}')
    print(manifest, end='')
    print('Filesystem only; OpenCode was not run. Inherited settings were not checked.')
    print('Role model pins are unchanged; provider/model access is required separately.')
    print('The Playwright skill is included; browser_cli and browser setup are not.')


if __name__ == '__main__':
    main()
