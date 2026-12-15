"""Fingerprint simulator rules and static sources, excluding training artifacts."""
import hashlib,json,os,platform
from pathlib import Path
from copy import deepcopy
ROOT=Path(__file__).resolve().parent


def model_manifest(config,root=ROOT):
    root=Path(root)
    paths=[]
    for folder,directories,names in os.walk(root):
        directories[:]=[d for d in directories if d not in ('training','visualizer','harness','__pycache__')]
        for name in names:
            p=Path(folder)/name
            if (p.suffix=='.py' and not name.startswith('test_') and name not in {'train.py','compare.py','constraints.py','process.py','collect.py'}
                or p.suffix=='.json' and p.is_relative_to(root/'data')
                or p.suffix=='.html' and p.is_relative_to(root/'data/sources')):
                paths.append(p)
    files={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}
    payload={'files':files,'config':deepcopy(config),'python':platform.python_version()}
    payload['sha256']=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return payload
