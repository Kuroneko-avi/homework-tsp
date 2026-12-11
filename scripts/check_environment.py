"""Run on the destination machine; executes actual CUDA model kernels."""
import argparse,json,os,platform,sys,subprocess,tempfile,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
def main():
 p=argparse.ArgumentParser();p.add_argument('--require-cuda',action='store_true');p.add_argument('--require-python313',action='store_true');p.add_argument('--output',default='environment_check.json');a=p.parse_args()
 info={'platform':platform.platform(),'python':sys.version,'processor':platform.processor(),'logical_cpus':os.cpu_count(),'errors':[]}
 if a.require_python313 and sys.version_info[:2]!=(3,13):info['errors'].append('Course target requires Python 3.13')
 try:
  import numpy as np,scipy,torch
  from tsp_pk.model import Net
  info.update(numpy=np.__version__,scipy=scipy.__version__,torch=torch.__version__,torch_cuda=torch.version.cuda,cuda_available=torch.cuda.is_available())
  if a.require_cuda and not torch.cuda.is_available():raise RuntimeError('CUDA is unavailable')
  dev=torch.device('cuda' if torch.cuda.is_available() else 'cpu');torch.set_num_threads(1)
  if dev.type=='cuda':
   prop=torch.cuda.get_device_properties(0);info.update(gpu=prop.name,vram_bytes=prop.total_memory,compute_capability=torch.cuda.get_device_capability(),compiled_architectures=torch.cuda.get_arch_list());torch.cuda.set_per_process_memory_fraction(.7)
  model=Net().to(dev);model.load_state_dict(torch.load(ROOT/'models/neufaco_ppo_tsp200.pt',map_location='cpu',weights_only=True)['model']);model.eval()
  x=torch.rand(128,2,device=dev);src=torch.arange(128,device=dev).repeat_interleave(4);dst=(src+torch.arange(1,5,device=dev).repeat(128))%128;ei=torch.stack([src,dst]);ea=torch.linalg.vector_norm(x[src]-x[dst],dim=1)[:,None]
  tick=time.perf_counter()
  with torch.inference_mode():y=model(x,ei,ea);assert torch.isfinite(y).all().item()
  if dev.type=='cuda':torch.cuda.synchronize()
  info.update(neural_kernel_test='passed',device=str(dev),sample_inference_seconds=time.perf_counter()-tick)
  from tsp_pk.engine import binary_path
  info['native_binary']=str(binary_path())
  with tempfile.TemporaryDirectory(prefix='tsp-pk-') as d:
   path=Path(d);inp=path/'sample.txt';inp.write_text('0 0 1 0 1 1 0 1 .5 .4\n')
   cp=subprocess.run([sys.executable,str(ROOT/'run.py'),'--input',str(inp),'--output',str(path/'result'),'--seconds','3','--reserve','.5','--no-neural'],capture_output=True,text=True,timeout=8)
   info['native_smoke_exit']=cp.returncode
   if cp.returncode:raise RuntimeError(cp.stderr+cp.stdout)
   summary=json.loads((path/'result/instance_001/summary.json').read_text());assert summary['native_launches']==1 and not summary['errors'];info['native_smoke']='passed'
 except Exception as exc:info['errors'].append(repr(exc))
 info['passed']=not info['errors'];Path(a.output).write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(info,ensure_ascii=False,indent=2));return 0 if info['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
