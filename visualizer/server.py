"""Local board editor and replay viewer. Run: python3 visualizer/server.py"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
if __name__ == "__main__":
    sys.path.insert(0, str(PROJECT))


def catalog():
    # Load the same patch overlays as the simulation worker.
    from env.combat.engine import CHAMPIONS
    from env.combat.items import CATALOG
    from env.combat.patch19_2 import PATCH
    portraits = {p.stem: '/' + p.relative_to(ROOT).as_posix() for p in (ROOT / 'portraits').glob('*')
                 if p.stem in CHAMPIONS and p.suffix in ('.webp', '.png') and p.is_file() and not p.is_symlink()}
    return {'champions': CHAMPIONS, 'items': CATALOG, 'patch': PATCH, 'portraits': portraits}


def run_combat(payload):
    if not isinstance(payload, dict):
        raise ValueError('Expected a board object')
    boards = payload.get('boards')
    if not isinstance(boards, list) or len(boards) != 2 or any(not isinstance(b, list) or not 1 <= len(b) <= 28 for b in boards):
        raise ValueError('Place between 1 and 28 units on each board')
    seed = payload.get('seed', 0)
    if type(seed) is not int or abs(seed) > 2**31:
        raise ValueError('Seed must be a 32-bit integer')
    # A fresh worker loads edits made by the simulator thread on every Run.
    # Timeout bounds a broken simulator without affecting the web server.
    worker = ('import json,sys; from env.combat import simulate; '
              'p=json.load(sys.stdin); '
              'json.dump(simulate(p["boards"],seed=p["seed"],snapshot_interval=.25,**p.get("options",{})),sys.stdout)')
    result = subprocess.run([sys.executable, '-c', worker], cwd=PROJECT,
                            input=json.dumps({'boards': boards, 'seed': seed, 'options': {k: payload[k] for k in ('augments', 'stage', 'domain_randomization') if k in payload}}),
                            capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise ValueError('Simulator could not run. ' + result.stderr.strip()[-1500:])
    return json.loads(result.stdout)


def training_history():
    store = PROJECT / 'data'
    records, cases = [], []
    for path in store.glob('**/runs/*/report.data.json'):
        try:
            data = json.loads(path.read_text())
            rows = []
            for case in data['cases']:
                rows.append({'case_id': case['id'], 'status': case['status'], 'loss': case['loss'],
                             'reasons': case['reasons'], 'augments': case.get('augments'), 'gaps': [g['id'] for g in case['candidate_gaps']],
                             'first_errors': [s.get('comparison', {}).get('first_mismatch') for s in case['runs']]})
            records.append({'id': path.parent.name, 'updated': path.stat().st_mtime,
                            'status': data['status'], 'summary': data['summary'], 'cases': rows,
                            'note': data.get('note', ''), 'before_after': data.get('before_after'),
                            'report_file': str(path)})
        except (OSError, ValueError, KeyError, TypeError):
            continue
    for path in store.glob('**/cases/*.data.json'):
        try:
            data = json.loads(path.read_text())
            cases.append({'id': data['id'], 'name': data.get('name', data['id']), 'source': data['source']})
        except (OSError, ValueError, KeyError, TypeError):
            continue
    records.sort(key=lambda x: x['updated'], reverse=True)
    return {'records': records[:100], 'cases': cases}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def respond(self, status, value):
        data = json.dumps(value).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == '/api/training':
            self.respond(200, training_history())
        elif self.path == '/api/catalog':
            try:
                self.respond(200, catalog())
            except (ValueError, OSError) as error:
                self.respond(503, {'error': str(error)})
        elif self.path in ('/', '/index.html', '/research.html', '/app.js', '/portraits.js', '/training.js', '/style.css'):
            super().do_GET()
        elif self.path.startswith('/portraits/') and self.path in catalog()['portraits'].values():
            super().do_GET()
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path != '/api/simulate':
            self.send_error(404)
            return
        # Accept only our same-origin page. No cross-origin compute endpoint.
        origin = self.headers.get('Origin')
        if origin and origin != f'http://{self.headers.get("Host")}':
            self.respond(403, {'error': 'Use this page from its localhost address'})
            return
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 128_000:
                raise ValueError('Board input must be below 128 KB')
            self.respond(200, run_combat(json.loads(self.rfile.read(size))))
        except (ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as error:
            self.respond(400, {'error': str(error)})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    print(f'TFT visualizer: http://127.0.0.1:{args.port}', flush=True)
    server.serve_forever()
