from pathlib import Path
import json,sys,os
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties,fontManager
from matplotlib.patches import FancyBboxPatch,FancyArrowPatch
ROOT=Path(__file__).resolve().parents[1];PK=ROOT.parents[1]
font_path=os.environ.get('TSP_REPORT_FONT')
if font_path:
 fontManager.addfont(font_path);font=FontProperties(fname=font_path)
else:
 available={f.name for f in fontManager.ttflist}
 family=next((x for x in ['Noto Sans CJK SC','Microsoft YaHei','SimHei','SimSun'] if x in available),None)
 if family is None:raise RuntimeError('Install a Chinese font or set TSP_REPORT_FONT to a .ttf/.ttc/.otf file.')
 font=FontProperties(family=family)
plt.rcParams.update({'font.family':font.get_name(),'font.size':10,'axes.unicode_minus':False,'axes.spines.top':False,'axes.spines.right':False,'figure.facecolor':'white','savefig.facecolor':'white'})
BLUE='#245b8b';ORANGE='#bd6228';GREEN='#277666';PURPLE='#76508d';GRAY='#667085'
def save(name,fig):
 fig.savefig(ROOT/'figures'/f'{name}.png',dpi=220,bbox_inches='tight');fig.savefig(ROOT/'figures'/f'{name}.svg',bbox_inches='tight');plt.close(fig)
 svg=ROOT/'figures'/f'{name}.svg'
 svg.write_text('\n'.join(line.rstrip() for line in svg.read_text(encoding='utf-8').splitlines())+'\n',encoding='utf-8')
# Architecture diagram
fig,ax=plt.subplots(figsize=(10,5.8));ax.set_xlim(0,10);ax.set_ylim(0,6);ax.axis('off')
def box(x,y,w,h,text,color='#edf3f8'):
 ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.08,rounding_size=.12',facecolor=color,edgecolor=BLUE,linewidth=1.1));ax.text(x+w/2,y+h/2,text,ha='center',va='center',fontsize=11)
def arrow(x1,y1,x2,y2,label='',rad=0):
 ax.add_patch(FancyArrowPatch((x1,y1),(x2,y2),arrowstyle='-|>',mutation_scale=13,linewidth=1.2,color=GRAY,connectionstyle=f'arc3,rad={rad}'))
 if label:ax.text((x1+x2)/2,(y1+y2)/2+.15,label,ha='center',fontsize=9,color='#344054')
box(3.1,4.95,3.8,.65,'输入坐标 → 校验与全题保底')
box(.35,2.75,3.5,1.45,'CPU：持续运行的 LKH\n传统候选与局部搜索\n安全轮次边界接收 / 合并')
box(6.15,2.75,3.5,1.45,'神经工作进程（目标 GPU）\n一次 GNN 边启发推理\n随当前路线产生动态提案','#f0f4ed')
box(3.0,.55,4,1.15,'父调度器：原始浮点裁决\n完整路线校验、历史最好解\nJSONL 追加 + flush、总截止')
arrow(3.8,4.9,2.1,4.3);arrow(6.2,4.9,7.9,4.3)
arrow(6.05,3.5,3.95,3.5,'候选边 / 完整路线')
arrow(2.1,2.65,3.6,1.8,'搜索结果');arrow(7.9,2.65,6.4,1.8,'候选结果')
arrow(7.1,1.1,9.8,2.7,rad=.25);ax.text(8.6,1.5,'最新最好路线',ha='center',fontsize=9,color=GRAY)
ax.text(5,.05,'实例内 CPU 与神经分支并行；跨实例目前按规模调度，尚未采用常驻 GPU 服务。',ha='center',fontsize=9,color=GRAY)
save('architecture',fig)
# Sample inputs
sys.path.insert(0,str(PK));from tsp_pk.data import load_instances
ins=load_instances(PK/'examples/topic6_sample_input.txt')
fig,axs=plt.subplots(2,3,figsize=(10,6.4))
for i,(ax,v) in enumerate(zip(axs.flat,ins)):
 xy=np.array(v['coordinates']);ax.scatter(xy[:,0],xy[:,1],s=6 if len(xy)<1000 else 2.5,color=BLUE,alpha=.75);ax.set(xlim=(0,1),ylim=(0,1),title=f'实例 {i+1}，n={len(xy)}');ax.set_aspect('equal');ax.grid(alpha=.16);ax.set_xticks([0,.5,1]);ax.set_yticks([0,.5,1])
fig.tight_layout(h_pad=2);save('sample_points',fig)
# Training
vals=json.loads((ROOT/'data/training_validation.json').read_text(encoding='utf-8'));fig,ax=plt.subplots(figsize=(8.5,3.8));xx=[r['epoch'] for r in vals];yy=[r['validation'] for r in vals]
ax.plot(xx,yy,'o-',color=BLUE,linewidth=2);ax.set(xlabel='训练 epoch（0 为训练前）',ylabel='验证集采样最短长度的均值',xticks=xx,ylim=(10,31));ax.grid(alpha=.2)
for x,y in zip(xx,yy):ax.annotate(f'{y:.3f}',(x,y),xytext=(0,9),textcoords='offset points',ha='center',fontsize=9)
fig.tight_layout();save('training_curve',fig)
# Historical (different metric and budget)
groups=json.loads((ROOT/'data/historical_analysis.json').read_text(encoding='utf-8'));methods=['neufaco_sparse','faco','neuopt_windows','lkh'];labels=['稀疏 NeuFACO','FACO 距离启发','局部 NeuOpt','LKH 对照'];colors=[BLUE,ORANGE,PURPLE,GREEN]
fig,axs=plt.subplots(1,2,figsize=(10,4.1))
for ax,inst in zip(axs,['rl11849','mona-lisa100K']):
 gg=[next(g for g in groups if g['instance']==inst and g['method']==m) for m in methods];x=np.arange(4);y=[g['mean_gap'] for g in gg];lo=[g['mean_gap']-g['min_gap'] for g in gg];hi=[g['max_gap']-g['mean_gap'] for g in gg]
 ax.bar(x,y,color=colors,width=.62);ax.errorbar(x,y,yerr=[lo,hi],fmt='none',color='#333333',capsize=3);ax.set_xticks(x);ax.set_xticklabels(labels,rotation=18,ha='right',fontsize=9);ax.set_title(inst);ax.set_ylabel('相对参考差距 / %');top=max(g['max_gap'] for g in gg);ax.set_ylim(0,top*1.3+.05);ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True)
 for i,g in enumerate(gg):ax.text(i,g['max_gap']+top*.045,f"{g['mean_gap']:.3f}%",ha='center',fontsize=9)
fig.text(.5,.01,'历史筛选：每例 600 秒、整数 EUC_2D、每项两种子；柱为均值，线为范围。',ha='center',fontsize=9,color=GRAY)
fig.tight_layout(rect=[0,.05,1,1]);save('historical_gap',fig)
# Route comparisons from saved submissions
rows=[json.loads(l) for l in (PK/'verification/course_output.jsonl').read_text(encoding='utf-8').splitlines()]
def length(xy,t):return float(np.linalg.norm(xy[t[1:]]-xy[t[:-1]],axis=1).sum())
fig,axs=plt.subplots(2,2,figsize=(9.5,8))
for row,idx in enumerate([0,3]):
 xy=np.array(ins[idx]['coordinates']);rr=[r for r in rows if r['instance_id']==idx+1];first=rr[0]['tour'];last=min(rr,key=lambda z:length(xy,np.array(z['tour'])-1))['tour']
 for col,(tour,desc,color) in enumerate([(first,'首次保底',ORANGE),(last,'最后保留',BLUE)]):
  t=np.array(tour)-1;ax=axs[row,col];ax.plot(xy[t,0],xy[t,1],color=color,lw=.65 if len(xy)>100 else 1.2);ax.scatter(xy[:,0],xy[:,1],s=8 if len(xy)<100 else 2,color=color);ax.set_aspect('equal');ax.set_xlim(0,1);ax.set_ylim(0,1);ax.set_title(f'n={len(xy)}，{desc}，长度 {length(xy,t):.4f}',fontsize=10);ax.set_xticks([0,.5,1]);ax.set_yticks([0,.5,1]);ax.grid(alpha=.1)
fig.tight_layout(h_pad=2,w_pad=2);save('routes',fig)
# Batch progression
events=json.loads((ROOT/'data/course_batch_summary.json').read_text(encoding='utf-8'))['events'];fig,axs=plt.subplots(2,3,figsize=(10,5.8))
for i,ax in enumerate(axs.flat,1):
 ev=[e for e in events if e['instance_id']==i];base=ev[0]['length'];tt=[e['seconds'] for e in ev]+[35];vv=[100*e['length']/base for e in ev]+[100*ev[-1]['length']/base];ax.step(tt,vv,where='post',color=BLUE);ax.set(xlim=(0,35),ylim=(35,105),title=f'实例{i}，n={len(ins[i-1]["coordinates"])}',xlabel='整批时间 / 秒',ylabel='占保底路线长度 / %');ax.grid(alpha=.18)
fig.tight_layout(h_pad=2);save('batch_progress',fig)
print('Generated 6 evidence-based figures')
