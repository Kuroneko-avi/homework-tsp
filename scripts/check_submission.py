"""Local checker for documented JSONL contract. Not the teacher's missing evaluator."""
import argparse,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tsp_pk.data import load_instances,float_length
p=argparse.ArgumentParser();p.add_argument('--input',required=True);p.add_argument('--submission',required=True);p.add_argument('--reference');p.add_argument('--report',required=True);a=p.parse_args()
instances=load_instances(a.input);best={};invalid=[]
for line_num,line in enumerate(Path(a.submission).read_text(encoding='utf-8-sig').splitlines(),1):
 try:
  row=json.loads(line);i=row['instance_id']-1;t=row['tour'];n=len(instances[i]['coordinates']) if 0<=i<len(instances) else 0
  assert n and len(t)==n+1 and all(isinstance(x,int) and not isinstance(x,bool) for x in t) and t[0]==t[-1] and sorted(t[:-1])==list(range(1,n+1))
  cost=float_length(instances[i]['coordinates'],[x-1 for x in t[:-1]])
  if i not in best or cost<best[i]:best[i]=cost
 except (ValueError,KeyError,IndexError,AssertionError,TypeError):invalid.append(line_num)
refs=[]
if a.reference:
 ref_instances=load_instances(a.reference);assert [x['coordinates'] for x in ref_instances]==[x['coordinates'] for x in instances]
 for i,line in enumerate(Path(a.reference).read_text(encoding='utf-8-sig').splitlines()):
  if not line.strip():continue
  t=[int(x)-1 for x in line.split('output',1)[1].split()];n=len(instances[i]['coordinates']);assert t[0]==t[-1] and sorted(t[:-1])==list(range(n));refs.append(float_length(instances[i]['coordinates'],t[:-1]))
rows=[]
for i,x in enumerate(instances):
 row={'instance_id':i+1,'nodes':len(x['coordinates']),'length':best.get(i)}
 if refs:row.update(reference_length=refs[i],gap_to_supplied_reference_percent=100*(best[i]/refs[i]-1) if i in best and refs[i] else None)
 rows.append(row)
report={'passed':not invalid and len(best)==len(instances),'covered':len(best),'instances':len(instances),'invalid_line_numbers':invalid,'results':rows,'scope':'format, Hamiltonian validity and raw floating distance; no timing enforcement; supplied reference optimality not independently proven'}
Path(a.report).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False,indent=2));raise SystemExit(0 if report['passed'] else 1)
