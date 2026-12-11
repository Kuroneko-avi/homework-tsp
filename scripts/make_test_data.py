"""Only synthetic interface/stress examples. Not a training or PK benchmark dataset."""
import argparse,json,random
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--nodes',type=int,default=1000);p.add_argument('--output',required=True);p.add_argument('--seed',type=int,default=72);a=p.parse_args()
rng=random.Random(a.seed);data={'name':f'synthetic_{a.nodes}','coordinates':[[rng.random(),rng.random()] for _ in range(a.nodes)]}
Path(a.output).write_text(json.dumps(data),encoding='utf-8')
