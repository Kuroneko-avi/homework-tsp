"""Teacher batch interface: one wall budget, all-instance fallback, flushed JSONL."""
import argparse,json,math,os,sys,time
from pathlib import Path

def main(start):
 p=argparse.ArgumentParser(description='Topic 6 PK: total batch wall-time, streaming JSONL')
 p.add_argument('--input',required=True);p.add_argument('--output',required=True)
 p.add_argument('--time_limit','--time-limit',dest='time_limit',type=float,default=600)
 p.add_argument('--device',choices=['auto','cpu','cuda'],default='auto');p.add_argument('--no-neural',action='store_true')
 p.add_argument('--seed',type=int,default=20261211);p.add_argument('--work-dir');p.add_argument('--checkpoint')
 p.add_argument('--neural-mode',choices=['both','candidates','proposals'],default='both')
 a=p.parse_args();deadline=start+a.time_limit
 if a.time_limit<=0:p.error('time_limit must be positive')
 for key in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ.setdefault(key,'1')
 from .data import load_instances,float_length
 from .protocol import atomic_json
 instances=load_instances(a.input);target=Path(a.output).resolve();target.parent.mkdir(parents=True,exist_ok=True)
 if target.exists():raise FileExistsError('Use a new output file; refusing to append stale submissions')
 work=Path(a.work_dir).resolve() if a.work_dir else target.with_suffix(target.suffix+'.work');work.mkdir(parents=True,exist_ok=True)
 best=[float('inf')]*len(instances);submitted=0;events=[];summaries=[]
 with target.open('w',encoding='utf-8',buffering=1) as stream:
  def submit(i,tour,source):
   nonlocal submitted
   if time.perf_counter()>=deadline:return
   n=len(instances[i]['coordinates'])
   if len(tour)!=n or sorted(tour)!=list(range(n)):raise ValueError('invalid outgoing tour')
   cost=float_length(instances[i]['coordinates'],tour)
   if cost>=best[i] or time.perf_counter()>=deadline:return
   best[i]=cost;stream.write(json.dumps({'instance_id':i+1,'tour':[x+1 for x in tour]+[tour[0]+1]},separators=(',',':'))+'\n');stream.flush();submitted+=1
   events.append({'instance_id':i+1,'seconds':time.perf_counter()-start,'length':cost,'source':source})
  # Pure standard-library fallback before importing NumPy/Torch or starting a solver.
  for i,ins in enumerate(instances):
   xy=ins['coordinates'];xmin=min(x for x,y in xy);ymin=min(y for x,y in xy);span=max(max(x for x,y in xy)-xmin,max(y for x,y in xy)-ymin,1e-30)
   def morton(j):
    x,y=xy[j];qx=min(65535,max(0,int((x-xmin)/span*65535)));qy=min(65535,max(0,int((y-ymin)/span*65535)));code=0
    for b in range(16):code|=((qx>>b)&1)<<(2*b);code|=((qy>>b)&1)<<(2*b+1)
    return code
   submit(i,sorted(range(len(xy)),key=morton),'batch_fallback')
  atomic_json(work/'initial_coverage.json',{'covered_instances':sum(math.isfinite(v) for v in best),'instances':len(instances),'seconds':time.perf_counter()-start})
  from .engine import solve
  # Initial scheduler: size-weighted allocation, small cases first, unused budget reclaimed.
  # This is an explicit heuristic pending validation on the supplied sample distributions.
  pending=sorted(range(len(instances)),key=lambda i:len(instances[i]['coordinates']))
  total_reserve=min(5.,max(.2,a.time_limit*.02))
  for pos,i in enumerate(pending):
   remaining=deadline-time.perf_counter()-total_reserve
   if remaining<.4:break
   rest=pending[pos:];weights=[math.sqrt(len(instances[j]['coordinates'])) for j in rest]
   allocation=remaining*weights[0]/sum(weights)
   # Reserve some time per outstanding instance rather than starving the smallest jobs.
   allocation=min(remaining,max(min(1.,remaining/len(rest)),allocation))
   begin=time.perf_counter()
   def callback(record,idx=i):submit(idx,[x-1 for x in record['route'][:-1]],record['source'])
   summary=solve(instances[i],work/f'instance_{i+1:03d}',budget=allocation,device=a.device,neural=not a.no_neural,seed=a.seed+i,reserve=min(.5,max(.08,allocation*.05)),start=begin,checkpoint=a.checkpoint,neural_mode=a.neural_mode,on_improvement=callback)
   summaries.append(dict(instance_id=i+1,**summary))
  stream.flush()
 report={'total_budget_seconds':a.time_limit,'wall_seconds':time.perf_counter()-start,'instances':len(instances),'covered_instances':sum(math.isfinite(v) for v in best),'submission_lines':submitted,'best_lengths':[v if math.isfinite(v) else None for v in best],'scheduler':'ascending size; remaining-budget allocation proportional to sqrt(n), unfinished input fallback already submitted; not performance tuned','events':events,'solvers':summaries}
 atomic_json(work/'batch_summary.json',report)
 print(json.dumps({k:report[k] for k in ['wall_seconds','covered_instances','instances','submission_lines']},ensure_ascii=False),file=sys.stderr)
 return 0 if report['covered_instances']==len(instances) and all(not s['errors'] for s in summaries) else 2
