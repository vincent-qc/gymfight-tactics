"""Private Google Drive snapshots for TFT data. Run python3 -m training.drive --help."""
import argparse
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
STATE = ROOT / '.drive-tft'
API = 'https://www.googleapis.com/drive/v3/files'
FIELDS = 'id,name,size,sha256Checksum,shared,parents,createdTime,trashed,mimeType'
PART = 96 * 1024**2
LOW_SPACE = 10 * 1024**3
BACKUP_INTERVAL = 24 * 60 * 60


def checksum(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024**2), b''):
            h.update(block)
    return h.hexdigest()


def gcloud(config, *args):
    exe = shutil.which('gcloud') or str(Path.home() / '.local/google-cloud-sdk/bin/gcloud')
    env = dict(os.environ, CLOUDSDK_CONFIG=str(Path.home() / '.config/tft-gcloud'),
               CLOUDSDK_CORE_DISABLE_USAGE_REPORTING='true', CLOUDSDK_COMPONENT_MANAGER_DISABLE_UPDATE_CHECK='true')
    if config.get('python'):
        env['CLOUDSDK_PYTHON'] = config['python']
    try:
        return subprocess.check_output([exe, *args], env=env, text=True).strip()
    except subprocess.CalledProcessError:
        raise RuntimeError('TFT Drive sign-in unavailable. Run ./drive login and approve Google access.') from None


class Drive:
    def __init__(self, config):
        self.account = config['account']
        self.config = config
        self.expiry = 0
        self.folder = config['folder']
        root = self.info(self.folder)
        if root['name'] != 'tft' or root.get('shared') is not False or root.get('trashed'):
            raise ValueError('Expected the original private tft folder')
        self.files = {}
        token = ''
        while True:
            query = urllib.parse.urlencode({'q': f"'{self.folder}' in parents and trashed=false",
                                            'fields': f'nextPageToken,files({FIELDS})',
                                            'pageSize': 1000, 'pageToken': token})
            result = self.request(API + '?' + query)
            for f in result['files']:
                if not re.fullmatch(r'(pack-[0-9a-f]{64}\.zip|index-[0-9a-f]{64}\.json\.gz)', f['name']):
                    continue
                if f['name'] in self.files:
                    raise ValueError('Duplicate Drive object: ' + f['name'])
                self.verify(f, f['name'])
                self.files[f['name']] = f
            token = result.get('nextPageToken')
            if not token:
                break

    def request(self, url, method='GET', data=None, headers=None, dest=None, session=False):
        if urllib.parse.urlsplit(url).hostname != 'www.googleapis.com' or not url.startswith('https://'):
            raise ValueError('Unexpected Google API endpoint')
        for attempt in range(8):
            if time.monotonic() >= self.expiry:
                self.token = gcloud(self.config, 'auth', 'print-access-token', '--account', self.account)
                self.expiry = time.monotonic() + 2400
            if hasattr(data, 'seek'):
                data.seek(0)
            req = urllib.request.Request(url, data=data, method=method,
                                         headers={'Authorization': 'Bearer ' + self.token, **(headers or {})})
            try:
                with urllib.request.urlopen(req, timeout=300) as response:
                    if session:
                        return response.headers['Location']
                    if dest:
                        with dest.open('wb') as f:
                            shutil.copyfileobj(response, f, length=1024**2)
                        return
                    return json.load(response)
            except urllib.error.HTTPError as err:
                body = err.read(4096).decode(errors='replace')
                if err.code == 401:
                    self.expiry = 0
                limited = err.code == 403 and any(
                    reason in body for reason in ('rateLimitExceeded', 'userRateLimitExceeded'))
                if attempt == 7 or (not limited and err.code not in (401, 429, 500, 502, 503, 504)):
                    raise RuntimeError(f'Drive HTTP {err.code}: {body[:500]}') from None
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                if attempt >= 3:
                    raise RuntimeError('Google Drive connection unavailable, rerun to resume') from None
            time.sleep(2**attempt)

    def info(self, fid):
        return self.request(API + '/' + urllib.parse.quote(fid, safe='') + '?fields=' + FIELDS)

    def verify(self, f, name):
        if (f['name'] != name or f.get('shared') is not False or f.get('trashed')
                or f['parents'] != [self.folder] or f.get('sha256Checksum') != name.split('-')[1][:64]):
            raise ValueError('Drive ownership, path or checksum mismatch: ' + name)

    def put(self, path, kind):
        name = kind + '-' + checksum(path) + ('.zip' if kind == 'pack' else '.json.gz')
        if name not in self.files:
            size = str(path.stat().st_size)
            url = 'https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable&fields=id'
            metadata = json.dumps({'name': name, 'parents': [self.folder]}).encode()
            session = self.request(url, 'POST', metadata, {'Content-Type': 'application/json',
                                   'X-Upload-Content-Length': size}, session=True)
            with path.open('rb') as f:
                result = self.request(session, 'PUT', f, {'Content-Length': size,
                                      'Content-Type': 'application/octet-stream'})
            remote = self.info(result['id'])
            self.verify(remote, name)
            if remote['size'] != size:
                raise ValueError('Drive size mismatch')
            self.files[name] = remote
        return name

    def get(self, name, path):
        self.request(API + '/' + self.files[name]['id'] + '?alt=media', dest=path)
        if checksum(path) != self.files[name]['sha256Checksum']:
            raise ValueError('Download checksum mismatch: ' + name)


def load_index(drive, tmp):
    newest = max((v for k, v in drive.files.items() if k.startswith('index-')),
                 key=lambda v: v['createdTime'], default=None)
    if not newest:
        return {}
    path = tmp / 'index.gz'
    drive.get(newest['name'], path)
    with gzip.open(path, 'rt') as f:
        rows = json.load(f)
    for key, record in rows.items():
        if (not key or Path(key).is_absolute() or '..' in Path(key).parts or
                record['pack'] not in drive.files or not re.fullmatch('[0-9a-f]{64}', record['sha'])):
            raise ValueError('Unsafe or incomplete backup index')
    return rows


def stamp(path):
    s = path.stat()
    return [s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_ino]


def scan(base, old, prefix=None):
    rows = dict(old)  # Local deletions never remove a remote file.
    start = base / prefix if prefix else base
    if (not start.is_dir() or not start.resolve().is_relative_to(base.resolve())
            or start.resolve() != base.resolve() / (prefix or '')
            or any(k.startswith('.') for k in Path(prefix or '').parts)):
        raise ValueError('Expected a directory under data/ without symlinks')
    for root, dirs, names in os.walk(start, onerror=raise_error):
        dirs[:] = sorted(d for d in dirs if not d.startswith('.') and d != '__pycache__')
        for name in sorted(names):
            path = Path(root) / name
            if name.startswith('.') or name.endswith(('.tmp', '.part', '.pyc')) or path.is_symlink():
                continue
            if not path.is_file():
                continue
            key = path.relative_to(base).as_posix()
            before = stamp(path)
            if old.get(key, {}).get('stamp') == before:
                continue
            sha = checksum(path)
            if stamp(path) != before:
                raise ValueError('File changed while scanning: ' + key)
            rows[key] = {'sha': sha, 'stamp': before}
    return rows


def raise_error(error):
    raise error


def backup(drive, base, old, tmp, prefix=None):
    rows = scan(base, old, prefix)
    if rows == old:
        print('No changes.')
        return
    known = {r['sha']: r['pack'] for r in old.values()}
    pending = {}
    for key, r in rows.items():
        if r['sha'] not in known:
            pending.setdefault(r['sha'], key)
    path = tmp / 'pack.zip'
    added = 0
    items = list(pending.items())
    while items:
        group = []
        with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=1) as z:
            while items and path.stat().st_size < PART:
                sha, key = items.pop()
                source = base / key
                if stamp(source) != rows[key]['stamp'] or source.is_symlink():
                    raise ValueError('File changed before archiving: ' + key)
                z.write(source, key)
                if stamp(source) != rows[key]['stamp']:
                    raise ValueError('File changed during archiving: ' + key)
                group.append((sha, key))
        name = drive.put(path, 'pack')
        added += path.stat().st_size
        for sha, key in group:
            known[sha] = name
        print(f'Verified {added / 1024**2:.1f} MiB, {len(items)} unique files left', flush=True)
    sources = {r['sha']: r['member'] for r in old.values()}
    sources.update(pending)
    for row in rows.values():
        row.update(pack=known[row['sha']], member=sources[row['sha']])
    path = tmp / 'index.gz'
    with gzip.GzipFile(str(path), 'wb', mtime=0) as f:
        f.write(json.dumps(rows, sort_keys=True, separators=(',', ':')).encode())
    print('Verified', drive.put(path, 'index'), len(rows), 'paths')


def restore(drive, base, rows, prefix, tmp):
    groups = {}
    matched = 0
    for key, row in rows.items():
        if key != prefix and not key.startswith(prefix.rstrip('/') + '/'):
            continue
        matched += 1
        path = base / key
        if path.resolve() != base.resolve() / key or path.is_symlink():
            raise ValueError('Unsafe restore path: ' + key)
        if path.exists():
            if path.is_file() and checksum(path) == row['sha']:
                continue
            raise ValueError('Refusing to overwrite local changes: ' + key)
        groups.setdefault(row['pack'], []).append((path, row))
    if not matched:
        raise ValueError('No matching backup path relative to data/')
    for name, records in groups.items():
        archive = tmp / 'pack.zip'
        drive.get(name, archive)
        with zipfile.ZipFile(archive) as z:
            for path, row in records:
                with z.open(row['member']) as source, (tmp / 'file').open('wb') as out:
                    shutil.copyfileobj(source, out)
                if checksum(tmp / 'file') != row['sha']:
                    raise ValueError('Corrupt file: ' + str(path))
                path.parent.mkdir(parents=True, exist_ok=True)
                os.link(tmp / 'file', path)
                (tmp / 'file').unlink()
    print('Restored', sum(map(len, groups.values())), 'files')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['backup', 'status', 'restore', 'login'], nargs='?', default='backup')
    p.add_argument('path', nargs='?', help='backup directory or restore path relative to data/')
    p.add_argument('--force', action='store_true', help='back up regardless of free space and cooldown')
    args = p.parse_args()
    if args.force and args.action != 'backup':
        p.error('--force is only available for backups')
    if (args.action == 'restore' and not args.path) or (args.path and args.action not in ('backup', 'restore')):
        p.error('Use backup [directory] or restore <path> relative to data/')
    if args.path and (Path(args.path).is_absolute() or '..' in Path(args.path).parts):
        p.error('Use a path relative to data/')
    guarded = args.action == 'backup' and not args.force
    if guarded:
        free = shutil.disk_usage(DATA).free
        if free >= LOW_SPACE:
            print(f'Skipped backup ({free / 1024**3:.1f} GiB free, threshold {LOW_SPACE / 1024**3:g} GiB). Drive was not contacted.')
            return
    if not (STATE / 'config.json').is_file():
        p.error('Missing local .drive-tft/config.json. See training/DRIVE.md.')
    config = json.loads((STATE / 'config.json').read_text())
    if args.action == 'login':
        gcloud(config, 'auth', 'login', config['account'], '--enable-gdrive-access', '--brief')
        return
    with (STATE / 'lock').open('w') as lock, tempfile.TemporaryDirectory(dir=STATE) as work:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        last = STATE / 'last-success'
        if guarded and last.exists() and time.time() - last.stat().st_mtime < BACKUP_INTERVAL:
            print('Skipped backup (successful check within 24 hours). Drive was not contacted.')
            return
        drive = Drive(config)
        rows = load_index(drive, Path(work))
        if args.action == 'backup':
            backup(drive, DATA, rows, Path(work), args.path)
            last.touch()
        elif args.action == 'restore':
            restore(drive, DATA, rows, args.path, Path(work))
        else:
            print(len(rows), 'paths,', len(drive.files), 'verified objects')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
