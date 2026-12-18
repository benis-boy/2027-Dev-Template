"""No network or inference. Synthetic timing counterexamples and catalog checks."""
import json
from pathlib import Path
import tempfile
import unittest
from report import row
from trial import ARMS, inputs


class Series(unittest.TestCase):
    def test_overlay(self):
        base=inputs('00','A')
        self.assertTrue(all(k.startswith('.opencode/') for k in base))
        for arm in ARMS[1:]:
            variant=inputs(arm,'A')
            self.assertEqual(set(base),set(variant))
            changed={k.split('/')[-1] for k in base if base[k]!=variant[k]}
            self.assertEqual(changed,{'orchestrator.md','worker.md'} if arm in ('03','05') else {'orchestrator.md'})
            self.assertNotIn(b'## Project-specific',variant['.opencode/agents/orchestrator.md'])

    def test_intervals(self):
        with tempfile.TemporaryDirectory() as folder:
            dest=Path(folder)
            (dest/'plan.json').write_text(json.dumps(dict(arm='00',task='X',inputs='a',runner='b')))
            ids=['ses_'+str(i)*26 for i in range(4)]
            sessions=[dict(id=s,agent='worker' if i else 'orchestrator',parent=ids[0] if i else None,
                           tools=[] if i else [dict(child=c) for c in ids[1:]]) for i,s in enumerate(ids)]
            def emit():
                (dest/'result.json').write_text(json.dumps(dict(sessions=sessions,seconds=10)))
            emit()
            def measure(bounds,lose_last=False):
                events=[dict(event='initialized',pid=1),dict(event='ready')]
                for i,(s,(a,b)) in enumerate(zip(ids,[(0,1),*bounds]),1):
                    events.append(dict(event='admitted',id=i,session_id=s,provider='github-copilot',
                                       model='gpt-6.2-sol',started_seconds=a))
                    events.append(dict(event='settled',id=i,ended_seconds=b,input_tokens=1,output_tokens=1,
                                       cached_input_tokens=0,cache_write_tokens=0,usage_usd=.001))
                if lose_last:events.pop()
                (dest/'meter.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in events))
                return row(dest)
            sequential=[(1,2),(2,3),(3,5)]
            self.assertEqual(measure(sequential)['worker_overlap_s'],0)
            self.assertEqual(measure([(1,6),(2,5),(3,7)])['worker_overlap_s'],4)
            incomplete=measure(sequential,True)
            self.assertFalse(incomplete['settled'])
            self.assertEqual(incomplete['known_usd'],.003)
            self.assertIsNone(incomplete['worker_overlap_s'])
            sessions[0]['tools'].pop();emit()
            self.assertFalse(measure(sequential)['settled'])


if __name__=='__main__':unittest.main()
