import json,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class BatchTests(unittest.TestCase):
 def test_all_instances_streamed_before_search_and_one_total_budget(self):
  with tempfile.TemporaryDirectory() as d:
   d=Path(d);inp=d/'input.txt';out=d/'output.jsonl'
   # Different scales and invalid reference tokens verify the reference is not parsed.
   inp.write_text('0 0 1 0 1 1 0 1 output ignored\n0 0 .1 0 .1 .1 0 .1 .03 .04\n')
   p=subprocess.run([sys.executable,str(ROOT/'solve_tsp.py'),'--input',str(inp),'--output',str(out),'--time_limit','3','--no-neural'],capture_output=True,text=True,timeout=7)
   self.assertEqual(p.returncode,0,p.stdout+p.stderr)
   rows=[json.loads(x) for x in out.read_text().splitlines()]
   self.assertEqual([x['instance_id'] for x in rows[:2]],[1,2])
   for r in rows:
    n=4 if r['instance_id']==1 else 5
    self.assertEqual(len(r['tour']),n+1);self.assertEqual(r['tour'][0],r['tour'][-1]);self.assertEqual(sorted(r['tour'][:-1]),list(range(1,n+1)))
   report=json.loads(out.with_suffix('.jsonl.work').joinpath('batch_summary.json').read_text())
   self.assertLess(report['wall_seconds'],3);self.assertEqual(report['covered_instances'],2)
if __name__=='__main__':unittest.main()
