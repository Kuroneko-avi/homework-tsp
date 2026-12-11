"""Create a self-contained source/weights/binaries/examples bundle with hashes."""
import hashlib,json,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def include(p):
 rel=p.relative_to(ROOT)
 return not any(x in ['.venv','.venv-report','build','__pycache__','.git','results'] for x in rel.parts) and p.name!='MANIFEST.json' and p.suffix not in ['.pyc','.o','.tmp']
def main():
 files=sorted(p for p in ROOT.rglob('*') if p.is_file() and include(p))
 manifest={str(p.relative_to(ROOT)):{'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size} for p in files}
 (ROOT/'MANIFEST.json').write_text(json.dumps({'files':manifest,'windows_runtime_status':'cross-compiled, target execution pending','includes':['Python project','Linux and Windows x64 native solvers','original LKH sources and integration patch','PPO checkpoint','teacher sample inputs only','verification evidence'],'excluded':['teacher reference tours','virtual environments','build artifacts']},indent=2),encoding='utf-8')
 target=ROOT.parent/'tsp_pk_portable.zip'
 with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for p in files+[ROOT/'MANIFEST.json']:z.write(p,Path(ROOT.name)/p.relative_to(ROOT))
 with zipfile.ZipFile(target) as z:
  assert z.testzip() is None
  for name,row in manifest.items():assert hashlib.sha256(z.read(ROOT.name+'/'+name)).hexdigest()==row['sha256']
 print(json.dumps({'path':str(target),'bytes':target.stat().st_size,'files':len(files)+1,'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'zip_integrity':'passed'}))
if __name__=='__main__':main()
