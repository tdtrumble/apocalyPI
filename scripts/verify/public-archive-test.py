#!/usr/bin/env python3
"""Check ignored payloads stay local and tracked payloads cannot evade the audit."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('public_archive', Path(__file__).with_name('public-archive.py'))
archive = importlib.util.module_from_spec(spec)
spec.loader.exec_module(archive)


class ArchiveTests(unittest.TestCase):
    def test_local_payloads_are_excluded(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/'.gitignore').write_text('/content/source/\n')
            (root/'content/source').mkdir(parents=True)
            payload = root/'content/source/private.pdf'
            payload.write_bytes(b'local document')
            (root/'README.md').write_text('Public instructions')
            self.assertTrue(archive.audit(root)['passed'])
            self.assertTrue(payload.exists())

    def test_tracked_payload_is_reported_despite_ignore(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            subprocess.run(['git','init','--quiet',str(root)],check=True)
            (root/'.gitignore').write_text('/content/source/\n')
            (root/'content/source').mkdir(parents=True)
            (root/'content/source/private.pdf').write_bytes(b'local document')
            subprocess.run(['git','-C',str(root),'add','--force','content/source/private.pdf'],check=True)
            result = archive.audit(root)
            self.assertFalse(result['passed'])
            self.assertIn('content/source/private.pdf',[i['path'] for i in result['issues']])

    def test_uppercase_rom_outside_payload_folder_is_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/'GAME.NES').write_bytes(b'local game')
            self.assertFalse(archive.audit(root)['passed'])

    def test_public_library_document_and_github_size_limit(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            library = root/'content/library'
            library.mkdir(parents=True)
            path = library/'public.pdf'
            path.write_bytes(b'%PDF-1.4')
            self.assertTrue(archive.audit(root)['passed'])
            with path.open('ab') as stream:
                stream.truncate(archive.GITHUB_FILE_LIMIT + 1)
            self.assertEqual(archive.audit(root)['issues'], [{
                'path': 'content/library/public.pdf',
                'reason': 'Exceeds the 100 MiB GitHub file limit',
            }])

    def test_workstation_details_are_reported_without_echoing_them(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            address = '192.168' + '.40.5'
            (root/'setup.txt').write_text('ssh pi@' + address)
            result = archive.audit(root)
            self.assertFalse(result['passed'])
            self.assertEqual(result['issues'][0]['path'], 'setup.txt')
            self.assertNotIn(address, repr(result))


if __name__ == '__main__':
    unittest.main(verbosity=2)
