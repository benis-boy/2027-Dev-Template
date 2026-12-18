"""Archive actual bytes, not installer output. No provider or trial launcher."""
import hashlib
import argparse
import sys
from pathlib import Path
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = HERE / 'O-Current.zip'


def live():
    files = [ROOT / 'AGENTS.md', *sorted((ROOT / '.opencode').rglob('*'))]
    return {p.relative_to(ROOT).as_posix(): p.read_bytes() for p in files if p.is_file()}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def frozen():
    raw = BASE.read_bytes()
    if digest(raw) != BASE.with_suffix('.sha256').read_text().strip():
        raise ValueError('archive drift')
    with ZipFile(BASE) as z:
        return {name: z.read(name) for name in z.namelist()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--freeze', action='store_true')
    action.add_argument('--fork', type=Path, help='new external working directory, not a trial')
    args = parser.parse_args()
    if args.freeze:
        with ZipFile(BASE, 'x') as z:
            for name, content in live().items():
                z.writestr(ZipInfo(name), content)
        with BASE.with_suffix('.sha256').open('x') as pin:
            print(digest(BASE.read_bytes()), file=pin)
    data = frozen()
    current = live()
    print(len(data), 'files;', digest(BASE.read_bytes()))
    if data != current:
        sys.exit('Live drift: ' + str(sorted(k for k in data.keys() | current.keys()
                                             if data.get(k) != current.get(k))))
    if args.fork:
        dest = args.fork.resolve()
        if not args.fork.is_absolute() or dest.is_relative_to(ROOT):
            sys.exit('Use a new absolute directory outside the checkout')
        dest.mkdir()
        for name, raw in data.items():
            target = dest / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as out:
                out.write(raw)
            if target.read_bytes() != raw:
                sys.exit('Incomplete fork; do not use')
        print(dest)
