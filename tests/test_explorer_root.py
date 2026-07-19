import asyncio
import sys
from pathlib import Path
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from retrocode import config
from retrocode.app import RetroCode, RemotePath


class RemotePathTests(unittest.TestCase):
    def test_remote_path_initialization(self):
        p = RemotePath("/foo/bar", is_dir=True)
        self.assertEqual(p.name, "bar")
        self.assertTrue(p.is_dir())
        self.assertFalse(p.is_file())

        p2 = RemotePath(p)
        self.assertEqual(p2.name, "bar")
        self.assertTrue(p2.is_dir())

    def test_remote_path_resolve_and_expanduser(self):
        p = RemotePath("/foo/bar", is_dir=False)
        self.assertEqual(p.resolve(), p)
        self.assertEqual(p.expanduser(), p)


class RetroCodeSshTests(unittest.TestCase):
    def test_on_directory_tree_directory_selected(self):
        app = RetroCode()
        
        # Mock notify method
        app.notify = MagicMock()
        
        event = MagicMock()
        event.path = "/some/remote/path"
        
        app.on_directory_tree_directory_selected(event)
        
        self.assertEqual(config.CURRENT_DIR, "/some/remote/path")
        app.notify.assert_called_once()


if __name__ == "__main__":
    unittest.main()
