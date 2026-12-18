"""Offline Design projection for the local DEFKLMPQ comparison.

Import on the same path as trial.py. Use the returned bytes as the whole input
tree; the launcher selects `design` and retains the control's default depth
(1), not trial.run's hard-coded depth 2. No prompt or runtime launch here.
"""

import json

# Import before assemble_arm to initialize the historical support-module paths.
from trial import inputs as baseline_inputs
from assemble_arm import (
    AGENTS, CONFIG, DESIGN_PATCH, DESIGN_PATCH_SHA, GOALS, PROJECT,
    replace_design_lines, verified_bytes, verified_control,
)


TASKS = tuple('DEFKLMPQ')
DELEGATES = (
    'agent-maintainer', 'frontend-tester', 'heavy-subagent', 'luna-reviewer',
    'luna-scout', 'luna-worker',
)
READ_ONLY = ('luna-reviewer', 'luna-scout')
ROLE_SKILLS = {
    'design': ('goal-oriented-design',),
    'heavy-subagent': ('goal-oriented-design',),
    'frontend-tester': ('playwright-cli',),
}
SUPPORT = (
    '.opencode/commands/', '.opencode/docs/', '.opencode/skills/',
)

# All three archived references describe the harness rather than this app:
# they reveal the experiment's choice of control, evaluation and proof gaps.
# Preserve the frozen skill/workflow and its normal reference paths, but make
# the lack of approved records explicit. No goal IDs, inferred goals or proof
# claims; absence does not request initialization or rebaselining.
GOAL_REFERENCES = {
    'index.md': (
        b'# Goal-oriented design references\n\n'
        b'The [goal tree](goal-tree.md) and [proof inventory](e2e-proof.md) '
        b'are unavailable. Use the authorized request and available project '
        b'evidence; do not infer approval, initialize, or rebaseline from '
        b'this absence.\n'
    ),
    'goal-tree.md': (
        b'# Product goal tree\n\nNo approved project goal tree is available.\n'
    ),
    'e2e-proof.md': (
        b'# Product proof inventory\n\nNo approved project proof inventory is available.\n'
    ),
}


def _rule(action, resource='*', effect='allow'):
    return dict(action=action, resource=resource, effect=effect)


def _project_role(raw, role):
    # Replace the *role-level* blanket grant, which otherwise wins over the
    # project fallback. Keep every non-permission byte (including the body).
    marker = b'\npermissions:\r\n'
    separator = b'\r\n---\r\n'
    head, found, tail = raw.partition(marker)
    goal_effect = b'allow' if role in ('design', 'heavy-subagent') else b'deny'
    original = (
        b'  - action: "*"\r\n    resource: "*"\r\n    effect: allow\r\n'
        b'  - action: skill\r\n    resource: goal-oriented-design\r\n    effect: '
        + goal_effect
    )
    if not found or not tail.startswith(original + separator):
        raise ValueError(f'unexpected frozen permissions for {role}')

    rules = [_rule('skill', 'logic-instruction')]
    rules.extend(_rule('skill', skill) for skill in ROLE_SKILLS.get(role, ()))
    if role in READ_ONLY:
        rules.extend(_rule(action, effect='deny') for action in ('edit', 'patch'))
    if role == 'design':
        rules.extend(_rule('subagent', target) for target in DELEGATES)
    elif role == 'heavy-subagent':
        # The body limits these targets to explicitly named emergency packets.
        # A depth-1 launcher still cannot dispatch grandchildren.
        rules.extend(_rule('subagent', target) for target in DELEGATES if target != role)
    block = '\r\n'.join(
        f'  - action: {rule["action"]}\r\n'
        f'    resource: {json.dumps(rule["resource"])}\r\n'
        f'    effect: {rule["effect"]}' for rule in rules
    ).encode('ascii')
    return head + marker + block + tail[len(original):]


def inputs(task: str) -> dict[str, bytes]:
    """Return a fresh in-memory trial tree for one of the eight assigned cases."""
    if task not in TASKS:
        raise ValueError(f'unknown Design trial task: {task!r}')

    baseline = baseline_inputs('00', task)
    # Frozen support files (including generic command documentation) and the
    # exact verified app projection. No baseline agents/config or ambient data.
    files = {
        path: raw for path, raw in baseline.items()
        if path.startswith((*SUPPORT, 'src/'))
        or (task == 'Q' and (path.startswith(('scripts/', 'netlify/functions/'))
                             or path in ('package.json', 'vite.config.ts')))
    }
    for filename, stub in GOAL_REFERENCES.items():
        path = f'{GOALS}/references/{filename}'
        if path not in files:
            raise ValueError(f'missing frozen goal reference: {filename}')
        files[path] = stub

    control = verified_control(PROJECT)
    patch = verified_bytes(
        PROJECT, {DESIGN_PATCH: DESIGN_PATCH_SHA}, 'Design portability patch',
    )[DESIGN_PATCH]
    control = replace_design_lines(control, patch)
    roles = {f'{AGENTS}/{role}.md': role for role in ('design', *DELEGATES)}
    if control.keys() != roles.keys() | {CONFIG}:
        raise ValueError('unexpected Design role inventory')
    config = json.loads(control[CONFIG])
    # Only local filesystem tools are open at the project level. Role rules
    # manage the skill/delegation exceptions and deny edits to read-only roles.
    config['permissions'] = [_rule('*', effect='deny')] + [
        _rule(action) for action in ('read', 'glob', 'grep', 'edit', 'patch')
    ]
    files[CONFIG] = (json.dumps(config, indent=2) + '\n').encode('utf-8')
    files.update({path: _project_role(control[path], role) for path, role in roles.items()})
    return files
