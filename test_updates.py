import unittest
from engine import edge_enabled
from updates import newest, VERSION
from pathlib import Path

class TestControls(unittest.TestCase):
    def test_lock(self):
        self.assertFalse(edge_enabled(True,False))
        self.assertTrue(edge_enabled(True,True))
        self.assertTrue(edge_enabled(False,False))
    def test_release(self):
        self.assertEqual(Path('VERSION').read_text().strip(),VERSION)
        def build(tag):
            return dict(tag_name=tag,assets=[dict(name='MousePro_Setup.exe')])
        self.assertIsNone(newest([build(VERSION),build('bad'),dict(build('v9.0.0'),draft=True)]))
        self.assertEqual(newest([build('v2.0.0-beta.10'),build('v2.0.0-beta.9')]),'v2.0.0-beta.10')
        self.assertEqual(newest([build('v2.0.0'),build('v2.0.0-beta.99')]),'v2.0.0')

class ShortcutTests(unittest.TestCase):
    def test_pair(self):
        from engine import shortcut
        self.assertEqual(shortcut(118,[118,119],False),('audio',-2))
        self.assertEqual(shortcut(119,[118,119],True),('screen',2))
        self.assertIsNone(shortcut(120,[118,119],True))

class DownloadTests(unittest.TestCase):
    def test_verified_update(self):
        import updates, io, threading, tempfile, hashlib
        from unittest.mock import patch
        data=b'test content'
        info=('v8.0.0',len(data),hashlib.sha256(data).hexdigest())
        with tempfile.TemporaryDirectory() as folder:
            def fetch(payload,stop=False):
                cancel=threading.Event()
                if stop: cancel.set()
                with patch('updates.urlopen',return_value=io.BytesIO(payload)):
                    return updates.download(info,Path(folder),lambda n:None,cancel)
            exe=fetch(data)
            self.assertEqual(exe.read_bytes(),data)
            with self.assertRaises(ValueError): fetch(data[:-1])
            with self.assertRaises(ValueError): fetch(b'x'*len(data))
            with self.assertRaises(InterruptedError): fetch(data,True)
            with patch('updates.subprocess.Popen') as launch:
                updates.install(exe,info)
                self.assertIn('/MOUSEPROUPDATE=1',launch.call_args.args[0])
                exe.write_bytes(b'x'*len(data))
                with self.assertRaises(ValueError): updates.install(exe,info)
                launch.assert_called_once()
