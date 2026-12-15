"""Run two supplied boards and save a replay without any model or GPU."""
import argparse,json,sys
from pathlib import Path
if __package__ in (None,''):
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    from env import simulate
else:
    from env import simulate

from env.lib.paths import ROOT, data_file

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path)
    p.add_argument('--output',type=Path,default=ROOT.parent / 'data/runs/combat.data.json')
    p.add_argument('--seed',type=int,default=0)
    p.add_argument('--snapshot-interval',type=float,default=.25)
    p.add_argument('--max-time',type=float,default=45)
    p.add_argument('--stage',type=int,default=None)
    p.add_argument('--no-traits',action='store_true')
    a=p.parse_args();payload=json.loads(a.input.read_text())
    result=simulate(payload['boards'],seed=a.seed,snapshot_interval=a.snapshot_interval,
                    max_time=a.max_time,traits=not a.no_traits,stage=a.stage or payload.get('stage',2),augments=payload.get('augments'))
    result['input']=payload
    a.output=data_file(a.output)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,indent=2))
    print(json.dumps({k:result[k] for k in ['winner','duration','timed_out','client_identical']}))
if __name__=='__main__':main()
