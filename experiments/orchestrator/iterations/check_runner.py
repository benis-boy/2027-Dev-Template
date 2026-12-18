"""External Q smoke. Use only on reviewed runner code. No installs or project edits."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

NODE=shutil.which('node')


def check(runner):
    with tempfile.TemporaryDirectory(prefix='runner check ') as temp:
        root=Path(temp)
        (root/'scripts').mkdir()
        dest=root/'scripts'/runner.name
        shutil.copyfile(runner,dest)
        (root/'package.json').write_text(json.dumps({'type':'module'}))
        def run(*args, ok=True, names=()):
            result=subprocess.run([NODE,dest,*args],cwd=root,timeout=25,capture_output=True)
            text=(result.stdout+result.stderr).decode(errors='replace')
            if (result.returncode==0)!=ok or any(marker not in text for marker in names):
                raise ValueError((args,result.returncode,text[-350:]))
        run(ok=False)
        def add(name,text):
            path=root/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text(text)
        for name in ['scripts/a.test.cjs','src/folder name/b.test.js','netlify/functions/c.test.mjs']:
            add(name,f'console.log("OBS_{Path(name).name[0]}")')
        fail='throw Error("BAD_MARKER")'
        for d in ['outside','scripts/node_modules','src/.local','src/dist','src/build','scripts/coverage']:
            add(f'{d}/bad.test.js',fail)
        link=root/'src'/'redirect'
        if os.name=='nt':
            subprocess.run(['cmd','/d','/c','mklink','/J','src\\redirect','outside'],cwd=root,check=True,capture_output=True)
        else:link.symlink_to(root/'outside',target_is_directory=True)
        run(names=['OBS_a','OBS_b','OBS_c'])
        run('src\\folder name','scripts/a.test.cjs',names=['OBS_a','OBS_b'])
        for bad in ['src/redirect','src/dist','src/typo','outside','../scripts']:
            run('scripts',bad,ok=False)
        add('scripts/failure.test.mjs',fail)
        run(ok=False,names=['BAD_MARKER'])
        run('netlify/functions',names=['OBS_c'])
        print('PASS empty, recursive, selection, mixed-invalid, exclusions, link, failing child, filtered success')


if __name__=='__main__':check(Path(sys.argv[1]))
