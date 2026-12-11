import argparse,json,os,sys,time
from pathlib import Path

def main(start=None):
    p=argparse.ArgumentParser(description='Asynchronous neural-guided LKH; raw floating Euclidean metric')
    p.add_argument('--input',required=True);p.add_argument('--output',required=True)
    p.add_argument('--seconds',type=float,default=600,help='budget per instance, including initialization')
    p.add_argument('--device',choices=['auto','cpu','cuda'],default='auto');p.add_argument('--no-neural',action='store_true')
    p.add_argument('--checkpoint');p.add_argument('--neural-mode',choices=['both','candidates','proposals'],default='both')
    p.add_argument('--seed',type=int,default=20261211);p.add_argument('--solver');p.add_argument('--reserve',type=float)
    p.add_argument('--torch-threads',type=int,default=1);p.add_argument('--gpu-memory-fraction',type=float,default=.7)
    a=p.parse_args();os.environ.setdefault('OMP_NUM_THREADS','1');os.environ.setdefault('MKL_NUM_THREADS','1');os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
    if not 0<a.gpu_memory_fraction<=.85:p.error('gpu-memory-fraction must be in (0, .85]')
    from .data import load_instances
    instances=load_instances(a.input)
    from .engine import solve
    output=Path(a.output);output.mkdir(parents=True,exist_ok=True);summaries=[]
    for i,instance in enumerate(instances):
        begin=start if i==0 and start is not None else time.perf_counter()
        result=solve(instance,output/f'instance_{i+1:03d}',budget=a.seconds,device=a.device,neural=not a.no_neural,seed=a.seed+i,solver=a.solver,reserve=a.reserve,torch_threads=a.torch_threads,gpu_memory_fraction=a.gpu_memory_fraction,start=begin,checkpoint=a.checkpoint,neural_mode=a.neural_mode)
        summaries.append(result);print(json.dumps({'instance':instance['name'],'length':result['best_length'],'errors':result['errors'],'wall_seconds':result['wall_seconds']},ensure_ascii=False),flush=True)
    (output/'summary.json').write_text(json.dumps(summaries,ensure_ascii=False,indent=2),encoding='utf-8')
    return 0 if all(not s['errors'] for s in summaries) else 2
