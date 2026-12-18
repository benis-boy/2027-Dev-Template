"""Account for explicit supervisor/maintenance session IDs; never print their content."""
import json
import subprocess
import sys
from decimal import Decimal


def charges(sid):
    data=json.loads(subprocess.run(['opencode.cmd','session','export',sid],capture_output=True,
                                  check=True,timeout=30).stdout,parse_float=Decimal)
    if data['info']['id']!=sid:
        raise ValueError('session mismatch')
    messages=[m for m in data['messages'] if m['type']=='assistant']
    if not messages or any('cost' not in m or m['cost'] is None for m in messages):
        raise ValueError('missing cost')
    return len(messages),sum(m['cost'] for m in messages)


if __name__=='__main__':
    total=Decimal(0)
    for i,sid in enumerate(dict.fromkeys(sys.argv[1:])):
        requests,usd=charges(sid)
        print(i,requests,usd)
        total+=usd
    print('session USD',total)
