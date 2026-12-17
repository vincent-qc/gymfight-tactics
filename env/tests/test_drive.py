import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from training import drive


class OfflineDrive:
    def __init__(self, folder):
        self.folder = folder
        self.files = {}

    def put(self, path, kind):
        name = kind + '-' + drive.checksum(path)
        shutil.copyfile(path, self.folder / name)
        self.files[name] = {'name': name, 'createdTime': len(self.files)}
        return name

    def get(self, name, path):
        shutil.copyfile(self.folder / name, path)


class DriveTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.tmp = Path(work.name)
        self.data = self.tmp / 'data'
        self.data.mkdir()
        self.cloud = OfflineDrive(self.tmp)

    def snapshot(self):
        rows = drive.load_index(self.cloud, self.tmp)
        drive.backup(self.cloud, self.data, rows, self.tmp)
        return drive.load_index(self.cloud, self.tmp)

    def test_duplicate_and_incremental_restore(self):
        a, b = self.data / 'a', self.data / 'b'
        a.write_bytes(b'first')
        b.write_bytes(b'first')
        (self.data / 'symlink').symlink_to(a)
        rows = self.snapshot()
        self.assertEqual(set(rows), {'a', 'b'})
        self.assertEqual(rows['a']['member'], rows['b']['member'])
        self.assertEqual(self.snapshot(), rows)
        self.assertEqual(len(self.cloud.files), 2)
        a.unlink()
        b.write_bytes(b'second')
        new = self.snapshot()
        self.assertEqual(rows['a'], new['a'])
        drive.restore(self.cloud, self.data, new, 'a', self.tmp)
        self.assertEqual(a.read_bytes(), b'first')
        drive.restore(self.cloud, self.data, new, 'a', self.tmp)
        b.write_bytes(b'local edits')
        with self.assertRaises(ValueError):
            drive.restore(self.cloud, self.data, new, 'b', self.tmp)

    def test_partitions_and_fails_closed_on_interruption(self):
        (self.data / 'a').write_bytes(b'aaa')
        (self.data / 'b').write_bytes(b'bbb')
        with patch.object(self.cloud, 'put', side_effect=OSError('network')), self.assertRaises(OSError):
            self.snapshot()
        self.assertFalse(self.cloud.files)
        with patch.object(drive, 'PART', 1):
            self.snapshot()
        self.assertEqual(len(self.cloud.files), 3)

    def test_remote_integrity(self):
        d = drive.Drive.__new__(drive.Drive)
        d.folder = 'private'
        name = 'pack-' + 'a'*64 + '.zip'
        f = {'name': name, 'parents': ['private'], 'shared': False, 'sha256Checksum': 'a'*64}
        d.verify(f, name)
        for bad in ({'shared': True}, {'parents': ['another']}, {'sha256Checksum': 'b'*64}):
            with self.assertRaises(ValueError):
                d.verify(dict(f, **bad), name)

    def test_api_upload_metadata_and_download(self):
        path = self.tmp / 'test.zip'
        path.write_bytes(b'payload')
        name = 'pack-' + drive.checksum(path) + '.zip'
        private = {'id': 'folder', 'name': 'tft', 'shared': False}
        record = {'id': 'file', 'name': name, 'sha256Checksum': drive.checksum(path),
                  'size': '7', 'shared': False, 'parents': ['folder']}

        def api(url, method='GET', data=None, headers=None, dest=None, session=False):
            if session:
                self.assertEqual(drive.json.loads(data)['parents'], ['folder'])
                return 'https://www.googleapis.com/upload/session'
            if method == 'PUT':
                self.assertEqual(data.read(), b'payload')
                return {'id': 'file'}
            if dest:
                dest.write_bytes(b'payload')
                return
            if 'pageSize' in url:
                return {'files': []}
            return private if '/folder?' in url else record

        with patch.object(drive.Drive, 'request', side_effect=api) as request:
            client = drive.Drive({'account': 'example', 'folder': 'folder'})
            self.assertEqual(client.put(path, 'pack'), name)
            count = request.call_count
            self.assertEqual(client.put(path, 'pack'), name)
            self.assertEqual(request.call_count, count)
            client.get(name, self.tmp / 'download.zip')

    def test_scoped_backup(self):
        (self.data / 'runs').mkdir()
        (self.data / 'runs/test').write_bytes(b'finished')
        (self.data / 'outside').write_bytes(b'exclude')
        drive.backup(self.cloud, self.data, {}, self.tmp, 'runs')
        self.assertEqual(list(drive.load_index(self.cloud, self.tmp)), ['runs/test'])
        with self.assertRaises(ValueError):
            drive.scan(self.data, {}, '../')

    def test_drive_quota_403_retries_but_access_denial_stops(self):
        from io import BytesIO
        from urllib.error import HTTPError

        client = drive.Drive.__new__(drive.Drive)
        client.expiry = float('inf')
        client.token = 'test'
        quota = HTTPError(drive.API, 403, 'quota', {}, BytesIO(b'{"reason":"rateLimitExceeded"}'))
        denied = HTTPError(drive.API, 403, 'denied', {}, BytesIO(b'{"reason":"forbidden"}'))
        with patch('training.drive.time.sleep') as sleep, patch(
                'training.drive.urllib.request.urlopen',
                side_effect=[quota, BytesIO(b'{"ok":true}'), denied]):
            self.assertEqual(client.request(drive.API), {'ok': True})
            with self.assertRaisesRegex(RuntimeError, 'forbidden'):
                client.request(drive.API)
            sleep.assert_called_once_with(1)

    def test_free_space_gate_and_manual_override(self):
        (self.tmp / 'config.json').write_text('{}')
        with patch.object(drive, 'STATE', self.tmp), patch.object(drive, 'Drive') as client, \
                patch.object(drive, 'load_index', return_value={}), patch.object(drive, 'backup') as backup, \
                patch.object(drive.shutil, 'disk_usage') as usage, patch.object(drive.sys, 'argv', ['drive', 'backup']):
            usage.return_value.free = drive.LOW_SPACE
            drive.main()
            client.assert_not_called()
            usage.return_value.free -= 1
            backup.side_effect = OSError('failed')
            with self.assertRaises(OSError):
                drive.main()
            backup.side_effect = None
            drive.main()
            drive.main()
            self.assertEqual(client.call_count, 2)
            self.assertEqual(backup.call_count, 2)
            usage.return_value.free = drive.LOW_SPACE * 2
            drive.sys.argv.append('--force')
            drive.main()
            self.assertEqual(backup.call_count, 3)
