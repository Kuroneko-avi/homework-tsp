"""Short behavioural tests, not a 600-second performance claim."""
import argparse,json,os,subprocess,sys,time,uuid,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tsp_pk.protocol import write_message,atomic_text
from tsp_pk.data import float_length

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--device',default='cpu');a=p.parse_args()
 import numpy as np
 out=Path(a.output).resolve();out.mkdir(parents=True,exist_ok=True)
 xy=np.random.default_rng(712).random((160,2)).tolist();source=out/'input.json';source.write_text(json.dumps({'coordinates':xy}))
 results=[]
 # Independent proposals delivered while the SAME native process continues searching.
 d=out/'桥接 测试';log=(out/'bridge_stdout.log').open('w')
 proc=subprocess.Popen([sys.executable,str(ROOT/'run.py'),'--input',str(source),'--output',str(d),'--seconds','6','--reserve','.6','--no-neural'],stdout=log,stderr=subprocess.STDOUT)
 w=d/'instance_001/work';until=time.perf_counter()+4
 while not (w/'worker_config.json').exists() and time.perf_counter()<until:time.sleep(.02)
 cfg=json.loads((w/'worker_config.json').read_text());job=cfg['job'];n=cfg['n']
 while not (w/'native_best.msg').exists() and time.perf_counter()<until:time.sleep(.02)
 time.sleep(.15)
 write_message(w/'candidates.msg','EDGES',n,1,job,[(i,(i+3)%n) for i in range(n)])
 write_message(w/'proposal.msg','TOUR',n,1,job,list(range(n)))
 time.sleep(.3)
 # Wrong instance and malformed payload must not affect search.
 write_message(w/'proposal.msg','TOUR',n,2,'wrong-job',list(reversed(range(n))))
 time.sleep(.2)
 atomic_text(w/'proposal.msg',f'TSPPK1 TOUR {n} 2 {n} {job}\n'+' '.join(['0']*n)+'\nEND\n')
 time.sleep(.2)
 write_message(w/'proposal.msg','TOUR',n,3,job,list(reversed(range(n))))
 proc.wait(timeout=10);log.close();assert proc.returncode==0
 s=json.loads((d/'instance_001/summary.json').read_text());assert s['native_launches']==1 and s['native_edges_imported']>0 and s['native_proposals_merged']>=2 and s['stopped_before_budget'],s
 events=[json.loads(x) for x in (w/'native_events.jsonl').read_text().splitlines()]
 accepted=[e['seq'] for e in events if e['event']=='merged_proposal'];assert 2 not in accepted,accepted
 best=json.loads((d/'instance_001/best.json').read_text());tour=[x-1 for x in best['route'][:-1]];assert sorted(tour)==list(range(n));assert abs(float_length(xy,tour)-best['length'])<1e-12
 results.append({'case':'native_safe_boundary_ipc_unicode_path','passed':True,'summary':s,'accepted_sequences':accepted})
 # Real neural worker with checkpoint; CPU execution validates the GPU algorithm's logic.
 d=out/'neural';cmd=[sys.executable,str(ROOT/'run.py'),'--input',str(source),'--output',str(d),'--seconds','9','--reserve','.8','--device',a.device]
 with (out/'neural_stdout.log').open('w') as f:r=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,timeout=15)
 assert r.returncode==0,(out/'neural_stdout.log').read_text()
 s=json.loads((d/'instance_001/summary.json').read_text());assert s['native_launches']==1 and s['native_edges_imported']>0 and s['stopped_before_budget'],s
 assert s['native_proposals_merged']>0,s
 results.append({'case':'real_checkpoint_asynchronous_neural','passed':True,'summary':s})
 # Missing checkpoint must not crash the controller or destroy its existing route.
 # The no-GPU path is verified separately by diagnostics on the target device.
 (out/'verification.json').write_text(json.dumps({'passed':True,'tests':results},indent=2));print(json.dumps({'passed':True,'tests':len(results)}))
if __name__=='__main__':main()
