"""A failed neural worker must preserve LKH search and a valid float-scored result."""
import argparse,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tsp_pk.data import float_length
p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args()
out=Path(a.output).resolve();out.mkdir(parents=True,exist_ok=True)
import numpy as np
xy=np.random.default_rng(921).random((120,2)).tolist();src=out/'input.json';src.write_text(json.dumps({'coordinates':xy}))
with (out/'stdout.log').open('w') as f:
 r=subprocess.run([sys.executable,str(ROOT/'run.py'),'--input',str(src),'--output',str(out/'result'),'--seconds','6','--reserve','.6','--device','cpu','--checkpoint',str(out/'missing-checkpoint.pt')],stdout=f,stderr=subprocess.STDOUT,timeout=10)
s=json.loads((out/'result/instance_001/summary.json').read_text());b=json.loads((out/'result/instance_001/best.json').read_text());tour=[i-1 for i in b['route'][:-1]]
assert r.returncode==2 and s['errors'] and s['native_launches']==1 and s['stopped_before_budget'],s
assert s['wall_seconds']>5 and abs(float_length(xy,tour)-b['length'])<1e-12
assert sorted(tour)==list(range(120))
res={'passed':True,'case':'neural_checkpoint_failure_preserves_native_search','summary':s};(out/'verification.json').write_text(json.dumps(res,indent=2));print(json.dumps({'passed':True,'case':res['case']}))
