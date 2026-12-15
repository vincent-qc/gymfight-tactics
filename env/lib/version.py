"""Fingerprint runtime code and rule assets, excluding collected data and runs."""
import hashlib, json, os, platform
from copy import deepcopy
from pathlib import Path
from env.lib.paths import ROOT


def model_manifest(config, root=ROOT):
    root = Path(root)
    paths = []
    for base in (root, root.parent / 'data/rules'):
        for folder, directories, names in os.walk(base):
            directories[:] = [d for d in directories if d not in ('training', 'visualizer', 'tests', 'agents', 'cli', '__pycache__')]
            for name in names:
                path = Path(folder) / name
                if base != root or path.suffix == '.py':
                    if path.suffix in ('.py', '.json', '.html'):
                        paths.append(path)
    files = {os.path.relpath(p, root): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}
    payload = {'files': files, 'config': deepcopy(config), 'python': platform.python_version()}
    payload['sha256'] = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    return payload
