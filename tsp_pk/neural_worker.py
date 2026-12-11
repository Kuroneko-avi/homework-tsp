"""Independent GPU worker: static learned candidates + incumbent-conditioned 2-opt proposals."""
import json,os,sys,time,traceback
from pathlib import Path
from .protocol import read_message,write_message,atomic_json

def main():
    root=Path.cwd();cfg=json.loads((root/'worker_config.json').read_text());job=cfg['job'];n=cfg['n'];deadline=time.perf_counter()+cfg['remaining_seconds']
    event_path=root/'neural_events.jsonl'
    def event(kind,**kw):
        with event_path.open('a',encoding='utf-8') as f:f.write(json.dumps(dict(event=kind,wall_time=time.time(),**kw))+'\n')
    def active():return time.perf_counter()<deadline and not (root/'stop.flag').exists()
    try:
        import numpy as np
        import torch
        from scipy.spatial import cKDTree
        from .model import Net
        torch.set_num_threads(cfg['torch_threads']);torch.set_num_interop_threads(1);torch.manual_seed(cfg['seed'])
        dev=cfg['device']
        if dev=='auto':dev='cuda' if torch.cuda.is_available() else 'cpu'
        if dev=='cuda' and not torch.cuda.is_available():raise RuntimeError('CUDA requested but unavailable; native LKH remains active')
        device=torch.device(dev)
        if device.type=='cuda':
            torch.cuda.set_per_process_memory_fraction(cfg['gpu_memory_fraction'])
            a=torch.ones(8,device=device);a.square().sum().item()  # Actual kernel check, not only device enumeration.
        event('device_ready',device=str(device),torch=torch.__version__,cuda=torch.version.cuda)
        xy=np.load('coordinates.npy');norm=(xy-xy.min(0));norm/=max(float(np.ptp(xy,axis=0).max()),1e-30)
        k=min(20,n-1);_,near=cKDTree(xy).query(xy,k=k+1,workers=1)
        near=np.array([row[row!=i][:k] for i,row in enumerate(near)],dtype=np.int64)
        src=np.repeat(np.arange(n),k);dst=near.ravel();x=torch.tensor(norm,dtype=torch.float32,device=device)
        ei=torch.tensor(np.stack((src,dst)),dtype=torch.long,device=device);ea=torch.linalg.vector_norm(x[ei[0]]-x[ei[1]],dim=1)[:,None]
        model=Net().to(device);ckpt=torch.load(cfg['checkpoint'],map_location='cpu',weights_only=True);model.load_state_dict(ckpt['model'],strict=True);model.eval()
        with torch.inference_mode():scores=model(x,ei,ea).reshape(n,k).clamp_min(1e-10)
        if not active():return
        top=scores.topk(min(2,k),dim=1).indices.cpu().numpy()
        edges=[(i,int(near[i,j])) for i in range(n) for j in top[i]]
        if cfg.get('neural_mode','both')!='proposals':
            write_message('candidates.msg','EDGES',n,1,job,edges);event('candidates_sent',edges=len(edges))
        if cfg.get('neural_mode')=='candidates':
            event('finished',cycles=0,proposals=0);return
        # The fixed heatmap is cached. Only route-conditioned proposal selection repeats.
        del model,ea,ei,x,ckpt
        coords=torch.tensor(xy,dtype=torch.float64,device=device);neighbors=torch.tensor(near,device=device)
        proposal_seq=0;incseq=0;cycles=0;last_proposal=None;generated=0
        with torch.inference_mode():
            while active():
                msg=read_message('incumbent.msg','TOUR',n,job,incseq)
                if msg:incseq,tour=msg;tour=np.array(tour,dtype=np.int64)
                elif incseq==0:time.sleep(.02);continue
                elif last_proposal is not None:tour=last_proposal.copy()
                tour_t=torch.tensor(tour,device=device);pos=torch.empty(n,dtype=torch.long,device=device);pos[tour_t]=torch.arange(n,device=device)
                # Sample edges according to PPO-trained scores. For each pair, compute exact 2-opt gain.
                sample_count=min(cfg['proposal_batch'],n*4)
                city=torch.randint(n,(sample_count,),device=device)
                choice=torch.multinomial(scores[city],1).squeeze(1);other=neighbors[city,choice]
                i=pos[city];j=pos[other];lo=torch.minimum(i,j);hi=torch.maximum(i,j)
                valid=(hi>lo+1)&~((lo==0)&(hi==n-1))
                aa=tour_t[lo];bb=tour_t[(lo+1)%n];cc=tour_t[hi];dd=tour_t[(hi+1)%n]
                dist=lambda u,v:torch.linalg.vector_norm(coords[u]-coords[v],dim=-1)
                gain=dist(aa,bb)+dist(cc,dd)-dist(aa,cc)-dist(bb,dd)
                gain=torch.where(valid,gain,torch.full_like(gain,-float('inf')))
                best=int(gain.argmax().item());value=float(gain[best].item());cycles+=1
                if (value>1e-12 or (cycles%20==0 and np.isfinite(value))) and active():
                    l=int(lo[best].item());h=int(hi[best].item());candidate=tour.copy();candidate[l+1:h+1]=candidate[l+1:h+1][::-1]
                    proposal_seq+=1;write_message('proposal.msg','TOUR',n,proposal_seq,job,candidate);last_proposal=candidate;generated+=1
                    event('proposal_sent',seq=proposal_seq,base_incumbent_seq=incseq,predicted_gain=value,diversification=value<=1e-12)
                else:last_proposal=None
                # Bounded GPU duty cycle and traffic; native solver never waits for this worker.
                time.sleep(cfg['proposal_interval'])
        atomic_json('neural_summary.json',dict(device=str(device),cycles=cycles,proposals=generated,peak_cuda_allocated_bytes=torch.cuda.max_memory_allocated() if device.type=='cuda' else 0))
        event('finished',cycles=cycles,proposals=generated)
    except Exception as exc:
        event('worker_failed',error=repr(exc));atomic_json('neural_error.json',{'error':repr(exc),'traceback':traceback.format_exc()});print(traceback.format_exc(),file=sys.stderr)
        sys.exit(2)
if __name__=='__main__':main()
