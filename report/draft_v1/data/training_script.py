"""Train the official NeuFACO GNN using its unmodified PPO routine."""
import argparse,time,csv
import numpy as np
import torch
from base import ROOT,setup,vendor,dump
vendor('NeuFACO/tsp')
from net import Net
from utils import gen_pyg_data
from aco import ACO
import train_ppo as upstream

def validation(model,data,n_ants=64):
    old=torch.get_rng_state();torch.manual_seed(9090);model.eval();out=[]
    with torch.no_grad():
        for pyg,d in data:
            h=model.reshape(pyg,model(pyg))+1e-10
            aco=ACO(d,n_ants,heuristic=h,device='cpu',local_search_type=None)
            values,_,_=aco.sample(start_node=None)
            out.append(float(values.min()))
    torch.set_rng_state(old)
    return float(np.mean(out))

def main():
    p=argparse.ArgumentParser();p.add_argument('--epochs',type=int,default=5);p.add_argument('--steps',type=int,default=20)
    p.add_argument('--batch',type=int,default=20);p.add_argument('--ants',type=int,default=64)
    p.add_argument('--nodes',type=int,default=200);p.add_argument('--name',default='neufaco');a=p.parse_args()
    setup(1234);upstream.DEVICE='cpu';upstream.USE_WANDB=False
    out=ROOT/'results'/f'{a.name}_training';out.mkdir(exist_ok=True)
    model=Net(gfn=False,value_head=True);initial={k:v.clone() for k,v in model.state_dict().items()}
    torch.save({'model':initial},ROOT/'models'/f'{a.name}_initial.pt')
    opt=torch.optim.Adam(model.parameters(),lr=.001)
    grad_updates=0
    def after_step(optimizer,args,kwargs):
        nonlocal grad_updates
        assert all(torch.isfinite(p).all() for p in model.parameters())
        grad_updates+=1
    opt.register_step_post_hook(after_step)
    gen=torch.Generator().manual_seed(77770)
    valcoords=torch.rand(16,a.nodes,2,generator=gen)
    data=[gen_pyg_data(x,a.nodes//10,start_node=None) for x in valcoords]
    np.save(out/'validation.npy',valcoords.numpy())
    train_gen=torch.Generator().manual_seed(101234)
    config={**vars(a),'seed':1234,'data_seed':101234,'lr':.001,'clip':.2,'ppo_epochs':4,
            'value_coeff':.5,'entropy_coeff':.01,'shared_energy_norm':True,'validation_instances':16,
            'upstream_function':'NeuFACO/tsp/train_ppo.py::train_instance','architecture':'official 12-layer GNN, width 32'}
    dump(out/'config.json',config)
    start=time.perf_counter();v0=validation(model,data,a.ants);values=[dict(epoch=0,validation=v0,seconds=time.perf_counter()-start)]
    print('INITIAL',v0,flush=True);best=float('inf')
    for epoch in range(a.epochs):
        for step in range(a.steps):
            tick=time.perf_counter()
            batch=[gen_pyg_data(torch.rand(a.nodes,2,generator=train_gen),a.nodes//10,start_node=None) for _ in range(a.batch)]
            upstream.train_instance(model,opt,batch,a.ants,shared_energy_norm=True,ppo_epochs=4,
                                    clip_ratio=.2,value_coeff=.5,entropy_coeff=.01,guided_exploration=False)
            print('BATCH',epoch+1,step+1,'seconds',round(time.perf_counter()-tick,2),'updates',grad_updates,flush=True)
        value=validation(model,data,a.ants);values.append(dict(epoch=epoch+1,validation=value,seconds=time.perf_counter()-start))
        payload={'model':model.state_dict(),'optimizer':opt.state_dict(),'epoch':epoch+1,'validation':value,'config':config}
        torch.save(payload,ROOT/'models'/f'{a.name}_last.pt')
        if value<best:best=value;torch.save(payload,ROOT/'models'/f'{a.name}_best.pt')
        dump(out/'validation.json',values);print('VALIDATION',epoch+1,value,'best',best,flush=True)
    delta=sum(float((model.state_dict()[k]-v).float().square().sum()) for k,v in initial.items() if v.is_floating_point())**.5
    dump(out/'summary.json',{'seconds':time.perf_counter()-start,'optimizer_steps':grad_updates,
          'train_instances':a.epochs*a.steps*a.batch,'initial_validation':v0,'best_validation':best,
          'state_l2_change':delta})
    print('TRAINING DONE',flush=True)

if __name__=='__main__':main()
