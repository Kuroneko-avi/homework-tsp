import argparse,os,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser();p.add_argument('--generator');p.add_argument('--jobs',type=int,default=4);a=p.parse_args()
 cmd=['cmake','-S',str(ROOT/'native'),'-B',str(ROOT/'build'),'-DCMAKE_BUILD_TYPE=Release']
 if a.generator:cmd+=['-G',a.generator]
 subprocess.run(cmd,check=True);subprocess.run(['cmake','--build',str(ROOT/'build'),'--config','Release','--parallel',str(a.jobs)],check=True)
 name='tsp_lkh.exe' if os.name=='nt' else 'tsp_lkh';(ROOT/'bin').mkdir(exist_ok=True)
 shutil.copy2(ROOT/'build/bin'/name,ROOT/'bin'/name);print(ROOT/'bin'/name)
if __name__=='__main__':main()
