"""Small integer and fractional instances compared against exact enumeration."""
import itertools,json,math,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tsp_pk.data import float_length
import numpy as np
rows=[]
for seed,scale in [(7,1),(19,.01),(28,10000)]:
 xy=(np.random.default_rng(seed).random((8,2))*scale).tolist()
 exact=min(float_length(xy,[0]+list(p)) for p in itertools.permutations(range(1,8)))
 with tempfile.TemporaryDirectory() as d:
  d=Path(d);src=d/'data.json';src.write_text(json.dumps({'coordinates':xy}))
  r=subprocess.run([sys.executable,str(ROOT/'run.py'),'--input',str(src),'--output',str(d/'run'),'--seconds','2','--reserve','.3','--no-neural'],capture_output=True,text=True,timeout=5)
  assert r.returncode==0,r.stdout+r.stderr
  best=json.loads((d/'run/instance_001/best.json').read_text());assert math.isclose(best['length'],exact,rel_tol=1e-12,abs_tol=1e-12),(best,exact)
  rows.append({'seed':seed,'coordinate_scale':scale,'nodes':8,'exact':exact,'result':best['length'],'passed':True})
(ROOT/'verification/exact_small.json').write_text(json.dumps({'passed':True,'cases':rows},indent=2));print(json.dumps({'passed':True,'cases':len(rows)}))
