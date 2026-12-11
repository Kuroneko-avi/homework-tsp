"""Parent owns the true float objective, deadlines, incumbent and durable output."""
from pathlib import Path
import json,os,subprocess,sys,time,uuid
from .protocol import atomic_json,atomic_text,read_message,write_message
from .data import float_length
ROOT=Path(__file__).resolve().parents[1]

def binary_path(explicit=None):
    if explicit:return Path(explicit).resolve()
    name='tsp_lkh.exe' if os.name=='nt' else 'tsp_lkh'
    for p in [ROOT/'bin'/name,ROOT/'build/bin'/name]:
        if p.is_file():return p
    raise FileNotFoundError('Native solver missing. Run python scripts/build_native.py first.')

def solve(instance,output,budget=600.,device='auto',neural=True,seed=20261211,solver=None,
          reserve=None,torch_threads=1,gpu_memory_fraction=.7,start=None,checkpoint=None,neural_mode="both",on_improvement=None):
    start=time.perf_counter() if start is None else start
    deadline=start+budget;reserve=min(5.,max(.15,budget*.02)) if reserve is None else reserve
    if budget<=0 or not 0<=reserve<budget:raise ValueError('invalid budget/reserve')
    out=Path(output).resolve();out.mkdir(parents=True,exist_ok=True)
    if (out/'best.json').exists():raise FileExistsError(f'result exists: {out}; use a fresh output directory')
    job=uuid.uuid4().hex;work=out/'work';work.mkdir();search_deadline=deadline-reserve
    import numpy as np
    xy=np.array(instance['coordinates'],dtype=np.float64);n=len(xy);cpu=None;gpu=None;handles=[];errors=[]
    best=float('inf');best_tour=None;incseq=0;events=[];last_native=0;last_gpu=0
    def elapsed():return time.perf_counter()-start
    def event(kind,**kw):
        row=dict(seconds=elapsed(),event=kind,**kw);events.append(row)
        with (out/'events.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+'\n')
    def offer(tour,source):
        nonlocal best,best_tour,incseq
        tour=[int(x) for x in tour]
        if len(tour)!=n or sorted(tour)!=list(range(n)):event('rejected_invalid_tour',source=source);return False
        value=float_length(instance['coordinates'],tour)
        if value>=best or time.perf_counter()>=search_deadline:return False
        incseq+=1;best=value;best_tour=tour
        record=dict(name=instance['name'],length=value,display_length=f'{value:.2f}',route=[x+1 for x in tour]+[tour[0]+1],index_base=1,closed=True,source=source,accepted_seconds=elapsed(),budget_seconds=budget)
        if on_improvement is not None:on_improvement(record)
        atomic_json(out/'best.json',record)
        atomic_text(out/'route.txt','output '+' '.join(map(str,record['route']))+'\n')
        write_message(work/'incumbent.msg','TOUR',n,incseq,job,tour)
        event('improvement',source=source,length=value,incumbent_seq=incseq)
        return True
    def stop_process(proc,label):
        if proc is None:return
        try:
            if proc.poll() is None:
                # Native bridge and worker poll stop.flag. Keep bounded room for serialization.
                try:proc.wait(timeout=max(.01,min(.35,deadline-time.perf_counter()-.1)))
                except subprocess.TimeoutExpired:proc.terminate()
            proc.wait(timeout=max(.01,min(.35,deadline-time.perf_counter()-.05)))
        except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=.2)
        event('process_exit',process=label,pid=proc.pid,returncode=proc.returncode)
    diagonal=float(np.hypot(*np.ptp(xy,axis=0)));scale=10_000_000/max(diagonal,1e-30)
    if not np.isfinite(scale):raise ValueError('coordinate scale not representable')
    delta=xy-xy.min(0);normalized=delta/max(float(np.ptp(xy,axis=0).max()),1e-30)
    q=np.clip(normalized*65535,0,65535).astype(np.uint64);code=np.zeros(n,dtype=np.uint64)
    for b in range(16):
        code|=((q[:,0]>>b)&1)<<(2*b);code|=((q[:,1]>>b)&1)<<(2*b+1)
    initial=np.argsort(code,kind='stable').tolist()
    offer(initial,'morton_fallback')
    if best_tour is None:raise TimeoutError('budget expired before a feasible route could be serialized')
    config=dict(name=instance['name'],nodes=n,budget_seconds=budget,reserve_seconds=reserve,device_requested=device,neural=neural,seed=seed,job=job,objective='sum of original-coordinate float64 Euclidean distances',integer_distance_scale=scale,per_tour_rounding_error_bound=n/(2*scale),timing='starts before input parsing/imports for first instance; all per-instance setup, CUDA initialization, search and output counted',gpu_memory_fraction=gpu_memory_fraction,neural_mode=neural_mode)
    atomic_json(out/'config.json',config)
    np.save(work/'coordinates.npy',xy)
    # LKH retains integer edge arithmetic. Only search uses the approximation;
    # every returned candidate is ranked using the original float objective above.
    lines=[f'NAME : pk_{job}','TYPE : TSP',f'DIMENSION : {n}','EDGE_WEIGHT_TYPE : EUC_2D','NODE_COORD_SECTION']
    for i,(x,y) in enumerate(delta*scale,1):lines.append(f'{i} {x:.17g} {y:.17g}')
    atomic_text(work/'problem.tsp','\n'.join(lines)+'\nEOF\n')
    atomic_text(work/'initial.tour',f'NAME : seed\nTYPE : TOUR\nDIMENSION : {n}\nTOUR_SECTION\n'+'\n'.join(str(x+1) for x in initial)+'\n-1\nEOF\n')
    atomic_json(work/'worker_config.json',dict(job=job,n=n,remaining_seconds=max(0,search_deadline-time.perf_counter()),device=device,seed=seed,checkpoint=str(Path(checkpoint).resolve() if checkpoint else ROOT/'models/neufaco_ppo_tsp200.pt'),neural_mode=neural_mode,torch_threads=torch_threads,gpu_memory_fraction=gpu_memory_fraction,proposal_batch=4096,proposal_interval=.08))
    try:
        if n<4 or diagonal==0:
            event('trivial_instance');return _finish(out,events,errors,best,elapsed(),config)
        exe=binary_path(solver)
        remaining=max(.001,search_deadline-time.perf_counter())
        par=['PROBLEM_FILE = problem.tsp','INITIAL_TOUR_FILE = initial.tour',f'SEED = {seed}','CANDIDATE_SET_TYPE = POPMUSIC','MAX_CANDIDATES = 5','SUBGRADIENT = NO','PRECISION = 1','MOVE_TYPE = 5','PATCHING_C = 3','PATCHING_A = 2','RECOMBINATION = IPT','RUNS = 100000','MAX_TRIALS = 100000','STOP_AT_OPTIMUM = NO','TRACE_LEVEL = 0',f'TIME_LIMIT = {remaining:.9f}']
        atomic_text(work/'solver.par','\n'.join(par)+'\n')
        env=os.environ.copy();env.update(TSP_PK_JOB=job,TSP_PK_SECONDS=str(remaining),OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
        log=(out/'native.log').open('w',encoding='utf-8');handles.append(log)
        cpu=subprocess.Popen([str(exe),'solver.par'],cwd=work,env=env,stdout=log,stderr=subprocess.STDOUT);event('native_started',pid=cpu.pid)
        if neural and time.perf_counter()<search_deadline:
            glog=(out/'neural.log').open('w',encoding='utf-8');handles.append(glog)
            genv=env.copy();genv['PYTHONPATH']=str(ROOT)+(os.pathsep+genv['PYTHONPATH'] if genv.get('PYTHONPATH') else '')
            gpu=subprocess.Popen([sys.executable,'-m','tsp_pk.neural_worker'],cwd=work,env=genv,stdout=glog,stderr=subprocess.STDOUT);event('neural_started',pid=gpu.pid)
        dead_gpu_reported=False
        while time.perf_counter()<search_deadline:
            msg=read_message(work/'native_best.msg','TOUR',n,job,last_native)
            if msg:last_native,tour=msg;offer(tour,'lkh')
            msg=read_message(work/'proposal.msg','TOUR',n,job,last_gpu)
            if msg:last_gpu,tour=msg;offer(tour,'neural_proposal')
            if cpu.poll() is not None:
                # A quick exact/ascent completion may publish between the first read and poll().
                final_msg=read_message(work/'native_best.msg','TOUR',n,job,last_native)
                if final_msg:last_native,tour=final_msg;offer(tour,'lkh_final')
                if cpu.returncode!=0:errors.append(f'native solver exited {cpu.returncode}')
                event('native_finished',pid=cpu.pid,returncode=cpu.returncode);break
            if gpu is not None and gpu.poll() is not None and not dead_gpu_reported:
                if gpu.returncode!=0:errors.append(f'neural worker exited {gpu.returncode}; LKH continued')
                event('neural_finished',pid=gpu.pid,returncode=gpu.returncode);dead_gpu_reported=True
            time.sleep(min(.025,max(0,search_deadline-time.perf_counter())))
    except Exception as exc:
        errors.append(repr(exc));event('controller_error',error=repr(exc))
    finally:
        atomic_text(work/'stop.flag','stop\n')
        stop_process(gpu,'neural');stop_process(cpu,'native')
        for h in handles:h.close()
    return _finish(out,events,errors,best,elapsed(),config)

def _finish(out,events,errors,best,wall,config):
    telemetry=[]
    p=out/'work/native_events.jsonl'
    if p.exists():
        for line in p.read_text().splitlines():
            try:telemetry.append(json.loads(line))
            except ValueError:pass
    result=dict(config,wall_seconds=wall,best_length=best,errors=errors,native_launches=sum(x['event']=='native_started' for x in events),native_edges_imported=sum(x.get('count',0) for x in telemetry if x['event']=='accepted_edges'),native_proposals_merged=sum(x['event']=='merged_proposal' for x in telemetry),native_merge_improvements=sum(x.get('count',0) for x in telemetry if x['event']=='merged_proposal'),stopped_before_budget=wall<config['budget_seconds'])
    atomic_json(out/'summary.json',result);return result
