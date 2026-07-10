import asyncio
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from retrocode.app import RetroCode


class DummyNode:
    def __init__(self, label="", data=None):
        self.label = label
        self.data = data
        self.allow_expand = False
        self.children = []
        self.is_expanded = False

    def add(self, label, data=None):
        child = DummyNode(label, data)
        self.children.append(child)
        return child

    def expand(self):
        self.is_expanded = True


class DummyTree:
    def __init__(self):
        self.root = DummyNode()
        self.children = []

    def clear(self):
        self.root = DummyNode()


class ExplorerRootTests(unittest.TestCase):
    def test_refresh_explorer_uses_stored_root_path(self):
        app = RetroCode()
        app.explorer_root_path = "/initial/root"
        app.remote_connected = False

        tree = DummyTree()
        with patch.object(app, "query_one", return_value=tree), patch("retrocode.app.os.listdir", return_value=["child"]):
            asyncio.run(app.refresh_explorer())

        self.assertEqual(tree.root.label, "/initial/root")
        self.assertEqual(tree.root.data, "/initial/root")


if __name__ == "__main__":
    unittest.main()
