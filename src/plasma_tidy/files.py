# SPDX-FileCopyrightText: 2026 Ivar
# SPDX-License-Identifier: GPL-3.0-or-later
"""What a folder stack asks of Tidy for a file: show it in the file manager, give it a new
name. The drawer can open files itself; these two need a program that can talk and ask."""

import os

from PyQt6.QtCore import QMetaType, QUrl
from PyQt6.QtDBus import QDBusArgument, QDBusConnection, QDBusInterface
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QInputDialog, QLineEdit, QMessageBox

from .consts import APP_NAME
from .i18n import tr


def show_file(url):
    """The file manager opens the file's folder with the file picked out. Without a file
    manager that offers this, the folder opens."""
    files = QDBusArgument()
    files.add([url], QMetaType.Type.QStringList.value)
    manager = QDBusInterface("org.freedesktop.FileManager1", "/org/freedesktop/FileManager1",
                             "org.freedesktop.FileManager1", QDBusConnection.sessionBus())
    reply = manager.call("ShowItems", files, "") if manager.isValid() else None
    if reply is None or reply.errorName():
        QDesktopServices.openUrl(QUrl(url).adjusted(QUrl.UrlFormattingOption.RemoveFilename))


def new_name_problem(folder, old, new):
    """Why a new name cannot be used, or "" when it can."""
    if not new or new in (".", ".."):
        return tr("A name is needed.")
    if "/" in new:
        return tr("A name cannot hold a /.")
    if new != old and os.path.exists(os.path.join(folder, new)):
        return tr("There is already something called {name} in this folder.").format(name=new)
    return ""


def rename_file(url):
    """Ask for a new name for a file and give it that, if it can have it."""
    path = QUrl(url).toLocalFile()
    if not path or not os.path.exists(path):
        return
    folder, old = os.path.split(path.rstrip("/"))
    new, ok = QInputDialog.getText(None, tr("Rename"), tr("New name:"), QLineEdit.EchoMode.Normal, old)
    new = new.strip()
    if not ok or new == old:
        return
    problem = new_name_problem(folder, old, new)
    if problem:
        QMessageBox.warning(None, APP_NAME, problem)
        return
    try:
        os.rename(path, os.path.join(folder, new))
    except OSError as e:
        QMessageBox.warning(None, APP_NAME, tr("The file could not be renamed: {why}").format(why=e.strerror))
