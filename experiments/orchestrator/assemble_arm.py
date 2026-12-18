"""Assemble one arm offline into a new disposable application root.

python experiments/orchestrator/assemble_arm.py {design,orchestrator} ABS_DEST [--raw-design]

Use a private local parent outside the repository. This copies inputs; it
does not activate OpenCode or isolate the trial from the host or evaluator.
"""

import argparse
import hashlib
import json
import re
import stat
from pathlib import Path

from stage_inputs import (
    AGENTS, CONFIG, FIXTURE, PROJECT, IncompleteOutput, app_records, checked_destination,
    inventory, plain, plain_directory_chain, unique_records, validate_records, verified_bytes,
    verified_control, write_new_tree,
)


ARMS = ('design', 'orchestrator')
SKILLS = '.opencode/skills'
GOALS = f'{SKILLS}/goal-oriented-design'
PLAYWRIGHT = f'{SKILLS}/playwright-cli'
ARCHIVE_SETUP = f'{FIXTURE}/setups/homepage'
EXPERIMENT = 'experiments/orchestrator'
DESIGN_PATCH = f'{EXPERIMENT}/design-portability.patch'
# Freeze the approved text as well as the raw base; no arbitrary overlay patches.
DESIGN_PATCH_SHA = '64efb445cac785f02c8c2db461ae57af053cc428d063a584273d3efdfb98642a'
PORTABLE_ROLES = {f'{AGENTS}/{name}.md'.encode('ascii') for name in (
    'design', 'frontend-tester', 'heavy-subagent', 'luna-reviewer', 'luna-scout', 'luna-worker',
)}
PLAYWRIGHT_REFERENCES = (
    'element-attributes', 'playwright-tests', 'pr-attachments', 'request-mocking',
    'running-code', 'session-management', 'storage-state', 'test-generation',
    'tracing', 'video-recording',
)

# Explicit source allowlist, not a copy of the archived setup or skill catalog.
SHARED_SOURCES = {
    'AGENTS.md': f'{EXPERIMENT}/shared/AGENTS.md',
    '.opencode/plugins/browser-cli/index.ts': f'{FIXTURE}/setups/browser-cli/index.ts',
    **{f'{PLAYWRIGHT}/{path}': f'{ARCHIVE_SETUP}/{PLAYWRIGHT}/{path}' for path in (
        'SKILL.md', *(f'references/{name}.md' for name in PLAYWRIGHT_REFERENCES),
    )},
    **{path: f'{EXPERIMENT}/shared/{path}' for path in (
        f'{SKILLS}/logic-instruction/SKILL.md',
        f'{SKILLS}/logic-instruction/references/scenarios.md',
    )},
    **{f'{GOALS}/{name}': f'{EXPERIMENT}/legacy-sources/goal-oriented-design/{name}'
       for name in ('SKILL.md', 'references/index.md')},
    **{f'{GOALS}/references/{name}': f'{ARCHIVE_SETUP}/{GOALS}/references/{name}'
       for name in ('goal-tree.md', 'e2e-proof.md')},
}
TREATMENT_SOURCES = {
    path: f'{EXPERIMENT}/treatment/{path}' for path in (
        *(f'{AGENTS}/{name}.md' for name in ('orchestrator', 'scout', 'worker', 'verifier')),
        f'{SKILLS}/goal-alignment/SKILL.md',
    )
}


def read_overlay(project, sources):
    files = {}
    for relative, source in sources.items():
        path = project / source
        plain_directory_chain(path.parent, 'overlay source parent')
        plain(path, stat.S_ISREG, 'overlay source')
        files[relative] = path.read_bytes()
    return files


def challenger_config(design):
    config = json.loads(design.decode('utf-8'), object_pairs_hook=unique_records)
    if not isinstance(config, dict) or config.get('default_agent') != 'design':
        raise ValueError('verified config does not select Design')
    config['default_agent'] = 'orchestrator'
    experimental = config.setdefault('experimental', {})
    if not isinstance(experimental, dict):
        raise ValueError('verified config experimental settings are not an object')
    experimental['subagent_depth'] = 2
    # V2 applies this fallback before the role's Markdown permission rules.
    config.setdefault('permissions', []).append({'action': 'skill', 'resource': '*', 'effect': 'deny'})
    return (json.dumps(config, indent=2, ensure_ascii=False) + '\n').encode('utf-8')


def replace_design_lines(control, patch):
    """Apply only zero-context, same-position, count-preserving LF replacements."""
    sections = re.split(rb'^diff --git ', patch, flags=re.MULTILINE)
    if sections[0] or not patch.endswith(b'\n') or b'\r' in patch or b'\x00' in patch:
        raise ValueError('malformed Design portability patch')
    adapted = control.copy()
    seen = set()
    replaced = 0
    for section in sections[1:]:
        lines = section[:-1].split(b'\n')  # the final LF is the separator, not payload
        header = lines[0].removeprefix(b'a/').split(b' b/')
        path = header[0]
        if (path not in PORTABLE_ROLES or path in seen or
                lines[:3] != [b'a/' + path + b' b/' + path, b'--- a/' + path, b'+++ b/' + path]):
            raise ValueError('unexpected or duplicate Design portability path')
        seen.add(path)
        relative = path.decode('ascii')
        if relative not in control:
            raise ValueError('Design portability patch base is missing a role')
        # Split on LF alone, retaining CR bytes in untouched CRLF lines and
        # retaining the final empty segment (or unterminated tail) verbatim.
        base = control[relative].split(b'\n')
        delimiters = (b'---', b'---\r')
        closing = next((i for i in range(1, len(base)) if base[i] in delimiters), None)
        if base[0] not in delimiters or closing is None or len(lines) == 3:
            raise ValueError('Design portability patch requires a role body with frontmatter')

        cursor, previous_end = 3, closing + 1
        while cursor < len(lines):
            hunk = re.fullmatch(rb'@@ -([1-9][0-9]*(?:,[1-9][0-9]*)?) \+\1 @@', lines[cursor])
            if not hunk:
                raise ValueError('unsupported Design portability hunk')
            first, _, size = hunk[1].partition(b',')
            start, count = int(first) - 1, int(size or b'1')
            end = start + count
            if start < previous_end or end >= len(base) or count > 10 - replaced:
                raise ValueError('Design portability range overlaps or falls outside the role body')
            old = lines[cursor + 1:cursor + 1 + count]
            new = lines[cursor + 1 + count:cursor + 1 + 2 * count]
            if (len(new) != count or any(not item.startswith(b'-') for item in old)
                    or any(not item.startswith(b'+') for item in new)):
                raise ValueError('unsupported Design portability hunk content')
            if base[start:end] != [item[1:] for item in old]:
                raise ValueError('Design portability patch does not match the exact LF base')
            changed = [item[1:] for item in new]
            if any(not after or after == before or after == b'---'
                   for before, after in zip(base[start:end], changed)):
                raise ValueError('invalid Design portability replacement line')
            base[start:end] = changed
            previous_end = end
            replaced += count
            cursor += 1 + 2 * count
        adapted[relative] = b'\n'.join(base)

    if seen != PORTABLE_ROLES or replaced != 10:
        raise ValueError('incomplete Design portability patch')
    return adapted


def check_guidance(app, guidance):
    # The shared document uses simple Markdown file links and inline app paths.
    links = re.findall(r'\]\(([^)]+)\)', guidance.decode('utf-8'))
    if any(link.split('#', 1)[0] not in app for link in links):
        raise ValueError('shared guidance has a link outside the frozen app file set')
    if ('index.html' not in app or 'src/main.tsx' not in app or 'PUBLISHING.md' not in app
            or any(not any(path.startswith(prefix) for path in app)
                   for prefix in ('src/', 'public/', 'netlify/'))):
        raise ValueError('shared guidance has a missing application entrypoint')


def assemble_arm(project, arm, destination, *, raw_design=False):
    """Write verified inputs at destination and return the aggregate SHA-256."""
    if arm not in ARMS:
        raise ValueError('unknown arm')
    if raw_design and arm != 'design':
        raise ValueError('--raw-design is only valid for design')
    project = project.resolve(strict=True)
    destination = checked_destination(project, destination)
    archive = project / FIXTURE
    records = app_records(archive)
    app_root = archive / 'homepage'
    if inventory(app_root) != records.keys():
        raise ValueError('app file set does not match the archived manifest')
    app = verified_bytes(app_root, records, 'app')
    control = verified_control(project)
    shared = read_overlay(project, SHARED_SOURCES)
    check_guidance(app, shared['AGENTS.md'])
    if arm == 'design':
        roles = control
        if not raw_design:
            patch = verified_bytes(project, {DESIGN_PATCH: DESIGN_PATCH_SHA}, 'Design portability patch')[DESIGN_PATCH]
            roles = replace_design_lines(control, patch)
    else:
        roles = {CONFIG: challenger_config(control[CONFIG]), **read_overlay(project, TREATMENT_SOURCES)}

    files = {}
    for group in (app, shared, roles):
        if files.keys() & group.keys():
            raise ValueError('assembly would overwrite an input file')
        files.update(group)
    paths = sorted(files)
    for path in shared.keys() | roles.keys():
        records[path] = hashlib.sha256(files[path]).hexdigest()
    validate_records(records, 'assembly')  # also rejects case and file/directory conflicts
    # Hash canonical UTF-8 records: lowercase file SHA-256, two spaces, POSIX
    # relative path, LF. The digest excludes the destination and file metadata.
    fingerprint = hashlib.sha256()
    for path in paths:
        fingerprint.update(f'{records[path]}  {path}\n'.encode('utf-8'))

    write_new_tree(destination, ((path, files[path]) for path in paths))
    return fingerprint.hexdigest()


def main():
    parser = argparse.ArgumentParser(
        usage='python experiments/orchestrator/assemble_arm.py {design,orchestrator} ABS_DEST [--raw-design]',
        description=__doc__.splitlines()[0],
    )
    parser.add_argument('arm', choices=ARMS)
    parser.add_argument('destination', metavar='ABS_DEST', type=Path,
                        help='new absolute disposable directory outside the repository')
    parser.add_argument('--raw-design', action='store_true',
                        help='stage unadapted Design for provenance only (not the scored control)')
    args = parser.parse_args()
    if args.raw_design and args.arm != 'design':
        parser.error('--raw-design is only valid for design')
    try:
        fingerprint = assemble_arm(PROJECT, args.arm, args.destination, raw_design=args.raw_design)
    except OSError as exc:
        parser.exit(1, f'assembly failed: filesystem error ({exc.strerror or type(exc).__name__})\n')
    except (UnicodeError, json.JSONDecodeError):
        parser.exit(1, 'assembly failed: invalid input encoding or JSON\n')
    except (ValueError, IncompleteOutput) as exc:
        parser.exit(1, f'assembly failed: {exc}\n')
    label = 'design-raw' if args.raw_design else args.arm
    print(f'{label} {fingerprint}')


if __name__ == '__main__':
    main()
