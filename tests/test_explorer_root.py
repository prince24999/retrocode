import asyncio
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from retrocode import config
from retrocode.app import RetroCode
from retrocode.menu import HamburgerMenu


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


class DummyApp:
    def __init__(self):
        self.called = []

    async def show_input_dialog(self, option):
        self.called.append(option)

    async def push_screen_wait(self, *args, **kwargs):
        raise AssertionError("menu should delegate to app")


class ExplorerRootTests(unittest.TestCase):
    def test_refresh_explorer_uses_stored_root_path(self):
        app = RetroCode()
        config.CURRENT_DIR = "/initial/root"
        app.remote_connected = False
        app.current_view_path = "/initial/root"

        tree = DummyTree()
        with patch.object(app, "query_one", return_value=tree), patch("retrocode.app.os.listdir", return_value=["child"]):
            asyncio.run(app.refresh_explorer())

        self.assertEqual(tree.root.label, "/initial/root")
        self.assertEqual(tree.root.data, "/initial/root")

    def test_selecting_node_does_not_change_current_dir_config(self):
        app = RetroCode()
        config.CURRENT_DIR = "/initial/root"
        app.remote_connected = False

        node = DummyNode("child", "/initial/root/child")
        app.on_tree_node_selected(type("Event", (), {"node": node})())

        self.assertEqual(config.CURRENT_DIR, "/initial/root")

    def test_refresh_does_not_override_root_config(self):
        app = RetroCode()
        config.CURRENT_DIR = "/initial/root"
        app.remote_connected = False

        tree = DummyTree()
        with patch.object(app, "query_one", return_value=tree), patch("retrocode.app.os.listdir", return_value=["child"]):
            asyncio.run(app.populate_explorer("/initial/root/child"))

        self.assertEqual(config.CURRENT_DIR, "/initial/root")
        self.assertEqual(tree.root.label, "/initial/root")
        self.assertEqual(tree.root.data, "/initial/root")

    def test_initialize_explorer_root_uses_current_working_directory(self):
        app = RetroCode()
        config.CURRENT_DIR = ""
        with patch("retrocode.app.os.getcwd", return_value="/home/vp"):
            root = app._initialize_explorer_root("/")

        self.assertEqual(root, "/home/vp")
        self.assertEqual(config.CURRENT_DIR, "/home/vp")

    def test_open_dialog_delegates_to_app_handler(self):
        menu = HamburgerMenu()
        app = DummyApp()
        menu.app = app

        asyncio.run(menu._open_dialog_after_close("New Folder"))

        self.assertEqual(app.called, ["New Folder"])


if __name__ == "__main__":
    unittest.main()
