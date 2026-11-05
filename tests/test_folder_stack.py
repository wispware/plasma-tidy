# SPDX-FileCopyrightText: 2026 Ivar
# SPDX-License-Identifier: GPL-3.0-or-later
"""A drawer that shows a folder: how it starts, and what its settings page gives back."""

import unittest
from unittest import mock

from tests import SRC  # noqa: F401

from PyQt6.QtCore import QStandardPaths
from PyQt6.QtWidgets import QApplication

import os
import tempfile

from plasma_tidy import widgets
from plasma_tidy.files import new_name_problem
from plasma_tidy.consts import DRAWER_DEFAULTS, FOLDER_PREVIEWS
from plasma_tidy.drawer_ui import DrawerPage, DrawerTab

app = QApplication.instance() or QApplication([])

PANEL = [{"id": 3, "type": "org.kde.plasma.kickoff", "index": 0},
         {"id": 5, "type": "org.kde.plasma.icontasks", "index": 1}]


def page_for(stacks=None, widgets=PANEL, **config):
    drawer = {"id": 60, "panel": 2, "config": dict(DRAWER_DEFAULTS, **config), "shortcut": ""}
    return DrawerPage(drawer, widgets, 1, stacks=stacks)


class NewStack(unittest.TestCase):
    def test_a_new_stack_shows_the_folder_in_a_fan(self):
        config = widgets.new_folder_stack("file:///home/someone/Downloads")
        self.assertEqual((config["content"], config["display"], config["popupStyle"],
                          config["targets"]), ("folder", "popup", "stack", []))
        self.assertEqual(config["folderUrl"], "file:///home/someone/Downloads")
        # In the panel: the folder's own icon, as large as the panel's other icons.
        self.assertEqual((config["icon"], config["iconLarge"]), ("folder", True))
        # Previews of pictures, documents and videos; not of text files or folders.
        kinds = {key for key, _, plugins in FOLDER_PREVIEWS
                 if set(plugins) & set(config["folderPreviews"])}
        self.assertEqual(kinds, {"pictures", "documents", "videos"})
        self.assertTrue(set(config) <= set(DRAWER_DEFAULTS) | {"tidyCommand", "textOpen",
                        "textClose", "textSettings", "textPaused", "uiTexts"})

    def test_known_folders_have_their_own_icon(self):
        places = {QStandardPaths.StandardLocation.DownloadLocation: "/home/someone/Downloads"}
        with mock.patch.object(widgets.QStandardPaths, "writableLocation",
                               lambda place: places.get(place, "/nowhere")):
            self.assertEqual(widgets.folder_icon("file:///home/someone/Downloads/"),
                             "folder-downloads")
            self.assertEqual(widgets.folder_icon("file:///home/someone/Elsewhere"), "folder")


class SettingsPage(unittest.TestCase):
    def test_a_widgets_drawer_keeps_its_folder_settings_untouched(self):
        page = page_for()
        values = page.values()
        self.assertEqual(values["content"], "widgets")
        self.assertEqual(values["folderUrl"], "")
        self.assertTrue(page.display.isEnabled())

    def test_the_folder_settings_come_back_as_set(self):
        page = page_for(content="folder", folderUrl="file:///home/someone/Pictures",
                        folderSort="name", folderDesc=False, folderPreviews=["ffmpegthumbs"])
        self.assertEqual(page.label(), "Pictures")
        self.assertFalse(page.display.isEnabled())
        values = page.values()
        self.assertEqual((values["folderUrl"], values["folderSort"], values["folderDesc"]),
                         ("file:///home/someone/Pictures", "name", False))
        self.assertEqual(values["folderPreviews"], ["ffmpegthumbs"])
        # Changed in the window.
        page.folder_path.setText("/tmp/Other")
        page.folder_sort.setCurrentIndex(page.folder_sort.findData("modified"))
        page.folder_order.setCurrentIndex(0)
        page.folder_hidden.setChecked(True)
        page.folder_previews["videos"][0].setChecked(False)
        page.folder_previews["text"][0].setChecked(True)
        values = page.values()
        self.assertEqual(values["folderUrl"], "file:///tmp/Other")
        self.assertEqual((values["folderSort"], values["folderDesc"], values["folderHidden"]),
                         ("modified", True, True))
        self.assertEqual(values["folderPreviews"], ["textthumbnail"])
        self.assertEqual(page.label(), "Other")

    def test_the_view_settings_come_back_as_set(self):
        page = page_for(content="folder", folderUrl="file:///tmp/x", folderView="grid",
                        folderFanMax=7, folderMax=50, folderColumns=6, folderIconSize=72,
                        folderOpenItem=False)
        values = page.values()
        self.assertEqual((values["folderView"], values["folderFanMax"], values["folderMax"],
                          values["folderColumns"], values["folderIconSize"],
                          values["folderOpenItem"]), ("grid", 7, 50, 6, 72, False))
        # A folder has its own look: the drawers' pop-up style is not for it. The fan's own
        # settings count only when the folder can be a fan.
        self.assertFalse(page.popup_style.isEnabled())
        self.assertFalse(page.stack_bend.isEnabled())
        page.folder_view.setCurrentIndex(page.folder_view.findData("auto"))
        self.assertTrue(page.stack_bend.isEnabled())

    def test_a_stack_has_its_own_icons_to_choose_from(self):
        keys = lambda page: [page.icon.itemData(i) for i in range(page.icon.count())]
        self.assertEqual(keys(page_for(content="folder", folderUrl="file:///tmp/x"))[:2],
                         ["folder", "pile"])
        self.assertNotIn("pile", keys(page_for()))

    def test_a_stack_can_go_into_another_drawer(self):
        drawer_type = "io.github.wispware.plasmatidy.drawer"
        widgets = PANEL + [{"id": 70, "type": drawer_type, "index": 2},
                           {"id": 71, "type": drawer_type, "index": 3}]
        page = page_for(stacks={70: "Downloads"}, widgets=widgets)
        self.assertEqual(page.targets[70][0].text(), "Folder stack: Downloads")
        self.assertNotIn(71, page.targets)       # a drawer of widgets: never inside another
        page.targets[70][0].setChecked(True)
        self.assertIn("70", page.values()["targets"])
        # A drawer does not list itself (this page is drawer 60).
        own = widgets + [{"id": 60, "type": drawer_type, "index": 4}]
        self.assertNotIn(60, page_for(stacks={60: "Self", 70: "Downloads"}, widgets=own).targets)

    def test_clicks_menu_and_dragging_come_back_as_set(self):
        page = page_for(content="folder", folderUrl="file:///tmp/x", folderClick="show",
                        folderMiddle="none", folderMenu=False, folderDrag=False)
        values = page.values()
        self.assertEqual((values["folderClick"], values["folderMiddle"], values["folderMenu"],
                          values["folderDrag"]), ("show", "none", False, False))
        self.assertEqual(values["folderSubdirs"], "inside")
        self.assertEqual(values["folderSubView"], "same")
        page.folder_sub_view.setCurrentIndex(page.folder_sub_view.findData("list"))
        self.assertEqual(page.values()["folderSubView"], "list")
        page.folder_subdirs.setCurrentIndex(page.folder_subdirs.findData("manager"))
        self.assertEqual(page.values()["folderSubdirs"], "manager")
        # Opened in the file manager, there is no look to choose for it.
        self.assertFalse(page.folder_sub_view.isEnabled())
        # A plain click always does something with the file: open it or show it.
        self.assertEqual([page.folder_click.itemData(i) for i in range(page.folder_click.count())],
                         ["open", "show"])

    def test_the_order_is_named_after_the_sorting(self):
        page = page_for(content="folder", folderUrl="file:///tmp/x")
        page.folder_sort.setCurrentIndex(page.folder_sort.findData("modified"))
        self.assertEqual(page.folder_order.itemText(0), "Newest")
        page.folder_sort.setCurrentIndex(page.folder_sort.findData("size"))
        self.assertEqual(page.folder_order.itemText(0), "Largest")


class Placing(unittest.TestCase):
    def test_a_stack_put_in_a_drawer_goes_next_to_its_arrow(self):
        drawer_type = "io.github.wispware.plasmatidy.drawer"
        widgets = PANEL + [{"id": 70, "type": drawer_type, "index": 2}]
        page = page_for(stacks={70: "Downloads"}, widgets=widgets, targets=["5"])
        page.targets[70][0].setChecked(True)
        plasma = mock.Mock()
        page.apply(plasma)
        plasma.move_beside.assert_called_once_with(70, 60, after=True)
        # Already in it: not moved again.
        plasma.reset_mock()
        page.apply(plasma)
        plasma.move_beside.assert_not_called()

    def test_with_the_contents_after_the_arrow_it_goes_before_it(self):
        drawer_type = "io.github.wispware.plasmatidy.drawer"
        widgets = PANEL + [{"id": 70, "type": drawer_type, "index": 2}]
        page = page_for(stacks={70: "Downloads"}, widgets=widgets, place="after")
        page.targets[70][0].setChecked(True)
        plasma = mock.Mock()
        page.apply(plasma)
        plasma.move_beside.assert_called_once_with(70, 60, after=False)


class Launcher(unittest.TestCase):
    def test_the_launcher_only_tells_tidy(self):
        text = widgets.stack_launcher(47, "Downloads", "folder-downloads")
        self.assertIn("Name=Downloads\n", text)
        self.assertIn("Icon=folder-downloads\n", text)
        self.assertIn("dbus-send --session", text)
        self.assertIn(".ToggleStack string:47\n", text)
        # Not in the application menu, and no busy pointer while "it starts".
        for line in ("NoDisplay=true", "StartupNotify=false"):
            self.assertIn(line + "\n", text)

    def tab_with(self, page, launchers):
        tab = mock.Mock()
        tab.pages = [page]
        tab.panels = [{"panel": 2, "widgets": PANEL}]
        tab.plasma = mock.Mock()
        tab.plasma.task_launchers.return_value = launchers
        tab.unpin_stack = lambda drawer_id, found=None: DrawerTab.unpin_stack(tab, drawer_id, found)
        return tab

    def test_switched_on_it_is_pinned_after_the_others(self):
        page = page_for(content="folder", folderUrl="file:///tmp/Downloads", folderLauncher=True)
        tab = self.tab_with(page, {5: ["applications:org.kde.dolphin.desktop"]})
        with tempfile.TemporaryDirectory() as apps, mock.patch.object(widgets, "APPS_DIR", apps):
            DrawerTab.sync_launchers(tab)
            self.assertTrue(os.path.exists(os.path.join(apps, "tidy-stack-60.desktop")))
            url = widgets.stack_launcher_url(60)
        tab.plasma.set_task_launchers.assert_called_once_with(
            5, ["applications:org.kde.dolphin.desktop", url])

    def test_switched_off_it_is_unpinned_and_gone(self):
        page = page_for(content="folder", folderUrl="file:///tmp/Downloads")
        with tempfile.TemporaryDirectory() as apps, mock.patch.object(widgets, "APPS_DIR", apps):
            url = widgets.stack_launcher_url(60)
            widgets.write_stack_launcher(60, "Downloads", "folder")
            tab = self.tab_with(page, {5: ["applications:a.desktop", url]})
            DrawerTab.sync_launchers(tab)
            self.assertFalse(os.path.exists(os.path.join(apps, "tidy-stack-60.desktop")))
        tab.plasma.set_task_launchers.assert_called_once_with(5, ["applications:a.desktop"])


class Renaming(unittest.TestCase):
    def test_what_a_new_name_may_not_be(self):
        with tempfile.TemporaryDirectory() as folder:
            open(os.path.join(folder, "taken.txt"), "w").close()
            self.assertEqual(new_name_problem(folder, "old.txt", "new.txt"), "")
            self.assertEqual(new_name_problem(folder, "old.txt", "old.txt"), "")
            self.assertNotEqual(new_name_problem(folder, "old.txt", ""), "")
            self.assertNotEqual(new_name_problem(folder, "old.txt", ".."), "")
            self.assertNotEqual(new_name_problem(folder, "old.txt", "a/b"), "")
            self.assertIn("taken.txt", new_name_problem(folder, "old.txt", "taken.txt"))


if __name__ == "__main__":
    unittest.main()
