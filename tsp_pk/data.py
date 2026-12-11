"""Teacher input adapter. Reference tours after 'output' are always discarded."""
import json
import math
from pathlib import Path

def _validate(coords):
    if not isinstance(coords,list) or not coords:raise ValueError('empty coordinates')
    result=[]
    for p in coords:
        if not isinstance(p,(tuple,list)) or len(p)!=2:raise ValueError('expected two coordinates per city')
        x,y=map(float,p)
        if not math.isfinite(x) or not math.isfinite(y):raise ValueError('coordinates must be finite')
        result.append([x,y])
    if len(result)>100000:raise ValueError('more than 100000 nodes: explicit implementation review required')
    return result

def load_instances(path):
    p=Path(path);text=p.read_text(encoding='utf-8-sig')
    if p.suffix.lower()=='.tsp':
        if 'NODE_COORD_SECTION' not in text:raise ValueError('only coordinate TSPLIB supported')
        pts=[]
        for line in text.split('NODE_COORD_SECTION',1)[1].splitlines():
            z=line.split()
            if not z or z[0]=='EOF':continue
            if len(z)!=3 or int(z[0])!=len(pts)+1:raise ValueError('non-consecutive TSPLIB node IDs')
            pts.append([float(z[1]),float(z[2])])
        return [{'name':p.stem,'coordinates':_validate(pts)}]
    if p.suffix.lower()=='.json':
        obj=json.loads(text)
        items=obj.get('instances',[obj]) if isinstance(obj,dict) else obj
        if not isinstance(items,list):raise ValueError('JSON expects instances list')
        if items and isinstance(items[0],list) and len(items[0])==2 and isinstance(items[0][0],(float,int)):
            items=[{'coordinates':items}]
        return [{'name':str(x.get('name',f'instance_{i+1}')),'coordinates':_validate(x['coordinates'])} for i,x in enumerate(items)]
    result=[]
    for i,line in enumerate(text.splitlines()):
        line=line.strip().strip('"')
        if not line or line.startswith('#'):continue
        prefix=line.split('output',1)[0];values=[float(x) for x in prefix.split()]
        if len(values)%2:raise ValueError(f'line {i+1}: odd coordinate count')
        result.append({'name':f'line_{i+1}','coordinates':_validate(list(map(list,zip(values[::2],values[1::2]))))})
    if not result:raise ValueError('no instances found')
    return result

def float_length(coords, tour):
    return math.fsum(math.hypot(coords[a][0]-coords[b][0],coords[a][1]-coords[b][1]) for a,b in zip(tour,tour[1:]+tour[:1]))
