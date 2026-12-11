"""Versioned, complete-file atomic messages. No shared mutable tour memory."""
from pathlib import Path
import json
import os
import time

def atomic_text(path, text, retries=12):
    path=Path(path);temp=path.with_name(path.name+f'.{os.getpid()}.tmp')
    temp.write_text(text,encoding='utf-8')
    for i in range(retries):
        try:os.replace(temp,path);return
        except PermissionError:
            if i+1==retries:raise
            time.sleep(.002)

def atomic_json(path, obj):
    atomic_text(path,json.dumps(obj,ensure_ascii=False,allow_nan=False,indent=2)+'\n')

def write_message(path, kind, n, seq, job, payload):
    if kind=='TOUR':
        count=len(payload);body=' '.join(str(int(x)) for x in payload)
    elif kind=='EDGES':
        count=len(payload);body='\n'.join(f'{int(a)} {int(b)}' for a,b in payload)
    else:raise ValueError('unknown message kind')
    atomic_text(path,f'TSPPK1 {kind} {n} {seq} {count} {job}\n{body}\nEND\n')

def read_message(path, kind, n, job, after=0):
    try:
        p=Path(path)
        if p.stat().st_size>max(4096,n*160):return None
        words=p.read_text(encoding='ascii').split()
        if len(words)<7 or words[0:2]!=['TSPPK1',kind] or int(words[2])!=n or words[5]!=job:return None
        seq,count=int(words[3]),int(words[4])
        if seq<=after or count<0 or words[-1]!='END':return None
        values=[int(x) for x in words[6:-1]]
        if kind=='TOUR':
            if count!=n or len(values)!=n or sorted(values)!=list(range(n)):return None
            return seq,values
        if count>4*n or len(values)!=2*count:return None
        pairs=list(zip(values[::2],values[1::2]))
        if any(a==b or min(a,b)<0 or max(a,b)>=n for a,b in pairs):return None
        return seq,pairs
    except (OSError,ValueError,UnicodeError):return None
