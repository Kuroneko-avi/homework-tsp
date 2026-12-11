"""Checkpoint-compatible NeuFACO inference with native PyTorch operations.
No torch-geometric, torch-scatter, CUDA extension or JIT compiler required.
"""
import torch
from torch import nn
from torch.nn import functional as F

class BatchNorm(nn.Module):
    def __init__(self,d):
        super().__init__();self.module=nn.BatchNorm1d(d)
    def forward(self,x):return self.module(x)

class EmbNet(nn.Module):
    def __init__(self,depth=12,units=32):
        super().__init__();self.depth=depth
        self.v_lin0=nn.Linear(2,units)
        for name in ['v_lins1','v_lins2','v_lins3','v_lins4']:
            setattr(self,name,nn.ModuleList([nn.Linear(units,units) for _ in range(depth)]))
        self.v_bns=nn.ModuleList([BatchNorm(units) for _ in range(depth)])
        self.e_lin0=nn.Linear(1,units);self.e_lins0=nn.ModuleList([nn.Linear(units,units) for _ in range(depth)])
        self.e_bns=nn.ModuleList([BatchNorm(units) for _ in range(depth)])
    def forward(self,x,edge_index,edge_attr):
        x=F.silu(self.v_lin0(x));w=F.silu(self.e_lin0(edge_attr));src,dst=edge_index
        count=torch.bincount(src,minlength=len(x)).clamp_min(1).to(x.dtype)[:,None]
        for i in range(self.depth):
            x0=x;w0=w;x1=self.v_lins1[i](x0);x2=self.v_lins2[i](x0);x3=self.v_lins3[i](x0);x4=self.v_lins4[i](x0)
            agg=torch.zeros_like(x0);agg.index_add_(0,src,torch.sigmoid(w0)*x2[dst]);agg=agg/count
            x=x0+F.silu(self.v_bns[i](x1+agg))
            w=w0+F.silu(self.e_bns[i](self.e_lins0[i](w0)+x3[src]+x4[dst]))
        return w
class ParNet(nn.Module):
    def __init__(self):
        super().__init__();self._dummy=nn.Parameter(torch.empty(0),requires_grad=False)
        self.lins=nn.ModuleList([nn.Linear(32,32),nn.Linear(32,32),nn.Linear(32,1)])
    def forward(self,x):
        for i,l in enumerate(self.lins):x=torch.sigmoid(l(x)) if i==2 else F.silu(l(x))
        return x.squeeze(-1)
class Net(nn.Module):
    def __init__(self):
        super().__init__();self.emb_net=EmbNet();self.par_net_heu=ParNet()
        self.value_net=nn.Sequential(nn.Linear(32,32),nn.ReLU(),nn.Linear(32,1))
    def forward(self,x,edge_index,edge_attr):return self.par_net_heu(self.emb_net(x,edge_index,edge_attr))
