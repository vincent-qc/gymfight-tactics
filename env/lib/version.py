"""Fingerprint runtime rules and fixed data, excluding agents, tests, and runs."""
import hashlib,json,os,platform
from copy import deepcopy
from pathlib import Path
from env.lib.paths import ROOT


def model_manifest(config,root=ROOT):
    root=Path(root);paths=[]
    for folder,directories,names in os.walk(root):
        directories[:]=[d for d in directories if d not in ('training','visualizer','tests','agents','cli','__pycache__')]
        for name in names:
            p=Path(folder)/name;parts=p.relative_to(root).parts
            if (p.suffix=='.py' and (len(parts)==1 or parts[0]in('combat','game','lib'))
                or p.suffix=='.json' and parts[0]in('data','game')
                or p.suffix=='.html' and 'sources'in parts):paths.append(p)
    files={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()for p in sorted(paths)}
    payload={'files':files,'config':deepcopy(config),'python':platform.python_version()}
    payload['sha256']=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return payload
