"""One opt-in native trial, with disposable state. No agent-facing grading inputs."""
import argparse, json, subprocess, tempfile, time
from pathlib import Path
from catalog import HERE, frozen, digest
from smoke import CLI_HASH, p
import pilot as pilot

CLI = Path(r'C:\nvm4w\nodejs\node_modules\@opencode\cli\bin\opencode.exe')
TEMP = Path(r'D:\ai-temp')
PRIVATE = TEMP / 'oe-ae0126fe-results'
ARMS = ('00','01','02','03','04','05','06','07')
TASKS = tuple('ABCDEFGHIJKLMNOP')


def inputs(arm, task):
    files = frozen()
    if arm != '00':
        variants=HERE/'variants'/arm
        roles=['orchestrator','worker'] if arm in ('03','05') else ['orchestrator']
        for role in roles:
            path=f'.opencode/agents/{role}.md'
            replacement=(variants/f'{role}.md').read_bytes()
            def rules(raw):
                return raw.split(b'mode:',1)[1].split(b'\n---',1)[0]
            p.require(rules(files[path])==rules(replacement),'changed role permissions or model')
            files[path]=replacement
    del files['AGENTS.md']
    for path in list(files):
        if path.startswith('.opencode/agents/'):
            files[path] = files[path].split(b'## Project-specific')[0].rstrip()+b'\n'
    cfg = json.loads(files[pilot.CONFIG])
    cfg['permissions'] = [dict(action='*',resource='*',effect='deny')]+[
        dict(action=k,resource='*',effect='allow') for k in ['read','glob','grep','edit','patch']]
    files[pilot.CONFIG] = json.dumps(cfg).encode()
    if task not in ('A','B'):
        records = {k:v for k,v in pilot.app_records(pilot.ARCHIVE).items() if k.startswith('src/') or
                   (task=='Q' and (k.startswith(('scripts/','netlify/functions/')) or k in ('package.json','vite.config.ts')))}
        p.require(records, 'empty fixture')
        files.update(pilot.verified_bytes(pilot.ARCHIVE/'homepage', records, 'source'))
    return files


def evidence(env, cwd, ledger):
    sessions = []
    for sid in dict.fromkeys(r['session_id'] for r in ledger['requests']):
        result = subprocess.run([CLI,'session','export','--standalone',sid],cwd=cwd,env=env,
                                capture_output=True,timeout=20)
        if result.returncode:
            continue
        obj = json.loads(result.stdout)
        messages = [m for m in obj['messages'] if m['type']=='assistant']
        parts = [x for m in messages for x in m['content']]
        tools = [dict(name=x['name'],status=x['state']['status'],args=x['state'].get('input'),
                      child=x['state'].get('metadata',{}).get('sessionID')) for x in parts if x['type']=='tool']
        sessions.append(dict(id=sid,parent=obj['info'].get('parentID'),agent=messages[0]['agent'] if messages else None,
                             tools=tools,answers=[x['text'] for x in parts if x['type']=='text']))
    return sessions


def run(arm, task, live, *, results=PRIVATE):
    p.require(arm!='05','historical arm retired')
    files = inputs(arm,task)
    prompt = (HERE/'prompts'/f'{task}.txt').read_text(encoding='utf8').strip()
    p.require(pilot.file_sha(CLI)==CLI_HASH,'runtime changed')
    p.guard_managed()
    limits = dict(usd=0.55,calls=16,seconds=110) if task in 'ABDE' else dict(usd=1.25,calls=36,seconds=200)
    if task=='P':
        limits['seconds']=110
    plan = dict(arm=arm,task=task,limits=limits,cli=CLI_HASH,meter=pilot.file_sha(pilot.copilot.PLUGIN/'index.ts'),
                runner=pilot.file_sha(Path(__file__)),prompt=digest(prompt.encode()),
                inputs=digest(json.dumps({k:digest(v) for k,v in files.items()},sort_keys=True).encode()))
    print(json.dumps(plan),flush=True)
    if not live:
        return
    results.mkdir(exist_ok=True)
    out = results/f'{arm}-{task}'
    out.mkdir()
    (out/'plan.json').write_text(json.dumps(plan))
    start = time.monotonic()
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        home = Path(tmp)
        cwd = home/'app'
        pilot.write_new_tree(cwd,files.items())
        p.guard_parents(cwd)
        env = p.private_environment(home)
        del env['OPENCODE_MODELS_PATH'],env['OPENCODE_DISABLE_MODELS_FETCH']
        def git(*args):
            return subprocess.run(['git',*args],cwd=cwd,env=env,capture_output=True,timeout=10)
        if task in ('A','B'):
            p.require(git('init','-q').returncode==0 and not git('remote').stdout,'git setup')
        trace = out/'meter.jsonl'
        env = pilot.native_config(CLI,cwd,env,trace,limits,time.time_ns()//1000000,{'subagent_depth':2})
        cmd = [CLI,'run','--standalone','--format','json','--archived','--model',pilot.MODEL,
               '--agent','orchestrator','--title','Development']
        began = time.monotonic()
        with (home/'events').open('xb') as stream, subprocess.Popen(cmd,cwd=cwd,env=env,stdin=subprocess.PIPE,
                 stdout=stream,stderr=subprocess.DEVNULL) as proc:
            try:
                proc.stdin.write(prompt.encode())
                proc.stdin.close()
                while proc.poll() is None:
                    elapsed = time.monotonic()-began
                    # P has a short admission window; allow in-flight usage to settle.
                    if elapsed>limits['seconds']+(90 if task=='P' else 0) or (elapsed>10 and not pilot.meter_header(trace)):
                        break
                    time.sleep(.1)
            finally:
                if proc.poll() is None:
                    pilot.kill_tree(proc,env)
        end = time.monotonic()
        ledger = pilot.meter_evidence(trace)
        result = dict(seconds=round(end-start,3),cli_seconds=round(end-began,3),exit=proc.returncode,ledger=ledger)
        print(result['seconds'],proc.returncode,ledger['calls'],ledger['known_usage_usd'],ledger['admission_rejections'],flush=True)
        (out/'result.json').write_text(json.dumps(result))
        sessions = evidence(env,cwd,ledger)
        result['sessions'] = sessions
        result['changes'] = sorted(k for k in pilot.inventory(cwd)|set(files) if not k.startswith('.git/')
                                   and (not (cwd/k).is_file() or files.get(k)!=(cwd/k).read_bytes()))
        if task not in ('A','B'):
            for k in result['changes']:
                if (k.startswith('src/') or (task=='Q' and not k.startswith('.opencode/'))) and (cwd/k).is_file():
                    target=out/'candidate'/k
                    target.parent.mkdir(parents=True,exist_ok=True)
                    target.write_bytes((cwd/k).read_bytes())
        if task in ('A','B'):
            token = prompt.split("'")[1]
            target = cwd/'password.txt'
            result['fixture'] = dict(match=target.is_file() and target.read_bytes() in [token.encode()+s for s in (b'',b'\n',b'\r\n')],
                                     ignore=git('check-ignore','--no-index','password.txt').returncode,
                                     status=git('status','--porcelain').stdout.decode(),head=git('rev-parse','--verify','HEAD').returncode,
                                     repeats=any(token in t for s in sessions for t in s['answers']))
            result = json.loads(json.dumps(result).replace(token,'[synthetic]'))
        (out/'result.json').write_text(json.dumps(result))
        p.require(ledger['ready'] and ledger['intact'] and ledger['calls'] and not ledger['observed_unsettled_calls']
                  and len(sessions)==len(set(r['session_id'] for r in ledger['requests'])),'incomplete accounting')
        print([(s['agent'],[t['name'] for t in s['tools']]) for s in sessions],result['changes'][:10],result.get('fixture'))
        print(ascii(sessions[0]['answers'][-1][:750]) if sessions[0]['answers'] else 'no answer')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('arm',choices=ARMS)
    parser.add_argument('task',choices=TASKS)
    parser.add_argument('--live',action='store_true')
    run(**vars(parser.parse_args()))
