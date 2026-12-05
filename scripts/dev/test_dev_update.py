"""Host checks for deployment payload validation; no network or Pi required."""
import io
import json
from pathlib import Path
import shutil
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from apply_update import read_payload, validate_catalog
import push_to_pi


class PayloadTests(unittest.TestCase):
    def test_catalog_requires_installed_files(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            data = json.dumps({'entries': [{'files': [{'path': 'article.html'}]}]})
            with self.assertRaisesRegex(ValueError, 'unavailable'):
                validate_catalog(data, base)
            (base / 'article.html').write_text('Installed article')
            validate_catalog(data, base)
            escape = json.dumps({'entries': [{'files': [{'path': '../outside.html'}]}]})
            with self.assertRaises(ValueError): validate_catalog(escape, base)

    def test_launcher_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / 'update.tar.gz'
            paths = push_to_pi.SCOPES['launcher']
            for name in paths:
                relative = Path('image/overlay') / name
                target = root / relative
                target.parent.mkdir(exist_ok=True, parents=True)
                if name == 'opt/apocalypi/catalog.json':
                    target.write_text('{"entries": []}', encoding='utf-8')
                else:
                    shutil.copyfile(push_to_pi.ROOT / relative, target)
            with patch.object(push_to_pi, 'ROOT', root):
                records = push_to_pi.bundle(archive, 'launcher')
            receipt, payload = read_payload(archive)
            self.assertEqual(receipt['files'], records)
            self.assertEqual(set(payload), {'opt/apocalypi/launcher.py', 'opt/apocalypi/catalog.json', *push_to_pi.CONTROLLER_FILES})

    def malformed(self, name, data, digest='wrong'):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / 'bad.tar.gz'
            with tarfile.open(archive, 'w:gz') as tar:
                receipt = json.dumps({'files': [{'path': name, 'bytes': len(data), 'sha256': digest}]}).encode()
                for member, content in ((name, data), ('receipt.json', receipt)):
                    info = tarfile.TarInfo(member)
                    info.size = len(content)
                    tar.addfile(info, io.BytesIO(content))
            with self.assertRaises(ValueError):
                read_payload(archive)

    def test_traversal_rejected(self):
        self.malformed('../../etc/passwd', b'bad')

    def test_unlisted_system_file_rejected(self):
        self.malformed('etc/ssh/sshd_config', b'bad')

    def test_corruption_rejected(self):
        self.malformed('opt/apocalypi/launcher.py', b'print(1)')


if __name__ == '__main__':
    unittest.main()
