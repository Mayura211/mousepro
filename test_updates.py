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
