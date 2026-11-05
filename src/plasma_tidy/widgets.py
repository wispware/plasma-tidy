# SPDX-FileCopyrightText: 2026 Ivar
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tidy's own Plasma widgets: writing them where Plasma finds them, and their settings."""

import json
import os
import sys

from PyQt6.QtCore import QStandardPaths, QUrl

from .consts import (APP_ICON, APP_NAME, APPS_DIR, DBUS_NAME, DISPLAY_POPUP, DRAWER_DEFAULTS, DRAWER_DIR, DRAWER_ID,
                     DRAWER_PAGE_TEXTS, FOLDER_PREVIEWS, FOLDER_PREVIEWS_DEFAULT,
                     FADE_DIR, FADE_ID, ICON_DIR, LICENSE, SYSTEM_ICON, TASKS_PINNED, TRAY_ICON,
                     TRAY_ICON_HIDDEN, VERSION)
from .i18n import tr
from .resources import (DRAWER_CONFIG_MODEL, DRAWER_CONFIG_QML, DRAWER_CONFIG_XML, DRAWER_QML, FADE_CONFIG_XML, FADE_QML, text)


def drawer_files():
    """The drawer widget as Plasma wants it on disk: {relative path: contents}."""
    metadata = {"KPlugin": {"Id": DRAWER_ID, "Name": f"{APP_NAME} Drawer",
                            "Name[nl]": f"{APP_NAME}-la",
                            "Description": "Tucks panel widgets away behind an arrow",
                            "Description[nl]": "Bergt paneelonderdelen op achter een pijltje",
                            "Icon": "arrow-right", "Category": "Utilities",
                            "Version": VERSION, "License": LICENSE},
                "KPackageStructure": "Plasma/Applet",
                "X-Plasma-API-Minimum-Version": "6.0"}
    return {"metadata.json": json.dumps(metadata, indent=4) + "\n",
            "contents/config/main.xml": DRAWER_CONFIG_XML.lstrip("\n"),
            "contents/config/config.qml": DRAWER_CONFIG_MODEL,
            "contents/ui/ConfigGeneral.qml": DRAWER_CONFIG_QML.lstrip("\n"),
            "contents/ui/main.qml": DRAWER_QML.lstrip("\n")}


def fade_files():
    """The fade helper as Plasma wants it on disk: {relative path: contents}."""
    metadata = {"KPlugin": {"Id": FADE_ID, "Name": f"{APP_NAME} desktop helper",
                            "Description": "Fades the desktop icons for Tidy; invisible",
                            "Icon": APP_ICON, "Category": "Utilities",
                            "Version": VERSION, "License": LICENSE},
                "KPackageStructure": "Plasma/Applet",
                "X-Plasma-API-Minimum-Version": "6.0",
                "NoDisplay": True}
    return {"metadata.json": json.dumps(metadata, indent=4) + "\n",
            "contents/config/main.xml": FADE_CONFIG_XML,
            "contents/ui/main.qml": FADE_QML.lstrip("\n")}


def icon_files():
    """Tidy's icons as the icon theme wants them on disk: {path below hicolor: contents}."""
    return {f"scalable/apps/{APP_ICON}.svg": text(f"icons/{APP_ICON}.svg"),
            f"16x16/apps/{APP_ICON}.svg": text(f"icons/{APP_ICON}-16.svg"),
            f"22x22/apps/{APP_ICON}.svg": text(f"icons/{APP_ICON}-22.svg"),
            f"scalable/apps/{TRAY_ICON}.svg": text(f"icons/{TRAY_ICON}.svg"),
            f"scalable/apps/{TRAY_ICON_HIDDEN}.svg": text(f"icons/{TRAY_ICON_HIDDEN}.svg")}


def new_drawer(targets, **more):
    """The settings a drawer starts with when Tidy adds it. Open programs stay in the panel:
    only the pinned ones that are not running go into the drawer. (Written out for each new
    drawer rather than made the widget's own default, so that drawers people have already
    keep doing what they did.)"""
    return dict(drawer_texts(), targets=targets, taskMode=TASKS_PINNED, **more)


def new_folder_stack(url, **more):
    """The settings a drawer starts with when it is to show a folder: a fan of its newest
    files out of the folder's own icon, with previews of pictures, documents and videos."""
    plugins = [p for key, _, names in FOLDER_PREVIEWS if key in FOLDER_PREVIEWS_DEFAULT
               for p in names]
    return dict(drawer_texts(), targets=[], content="folder", folderUrl=url,
                folderPreviews=plugins, display=DISPLAY_POPUP, popupStyle="stack",
                icon="folder", iconCustom=folder_icon(url), iconLarge=True, **more)


def folder_icon(url):
    """The icon of a folder by what it is: Downloads, Pictures and the like have their own."""
    path = QUrl(url).toLocalFile().rstrip("/") or url
    places = {QStandardPaths.StandardLocation.DownloadLocation: "folder-downloads",
              QStandardPaths.StandardLocation.DocumentsLocation: "folder-documents",
              QStandardPaths.StandardLocation.PicturesLocation: "folder-pictures",
              QStandardPaths.StandardLocation.MusicLocation: "folder-music",
              QStandardPaths.StandardLocation.MoviesLocation: "folder-videos",
              QStandardPaths.StandardLocation.DesktopLocation: "user-desktop",
              QStandardPaths.StandardLocation.HomeLocation: "user-home"}
    for place, icon in places.items():
        if QStandardPaths.writableLocation(place).rstrip("/") == path:
            return icon
    return "folder"


def stack_launcher_path(drawer_id):
    return os.path.join(APPS_DIR, f"tidy-stack-{drawer_id}.desktop")


def stack_launcher_url(drawer_id):
    return QUrl.fromLocalFile(stack_launcher_path(drawer_id)).toString()


def stack_launcher(drawer_id, name, icon):
    """The launcher that stands for a folder stack among the task manager's pinned programs.
    A click on it tells Tidy, which tells the stack to open; it starts no program and shows
    no busy pointer. Hidden from the application menu."""
    return "\n".join([
        "[Desktop Entry]", "Type=Application", f"Name={name}", f"Icon={icon}",
        f"Exec=dbus-send --session --type=method_call --dest={DBUS_NAME} / "
        f"{DBUS_NAME}.ToggleStack string:{drawer_id}",
        "NoDisplay=true", "StartupNotify=false", "X-KDE-StartupNotify=false", ""])


def write_stack_launcher(drawer_id, name, icon):
    os.makedirs(APPS_DIR, exist_ok=True)
    path = stack_launcher_path(drawer_id)
    text = stack_launcher(drawer_id, name.replace("\n", " "), icon)
    try:
        with open(path) as f:
            if f.read() == text:
                return
    except OSError:
        pass
    with open(path, "w") as f:
        f.write(text)


def remove_stack_launcher(drawer_id):
    try:
        os.remove(stack_launcher_path(drawer_id))
    except OSError:
        pass


def install_drawer():
    """Write Tidy's widgets (the drawer and the fade helper) where Plasma finds them, and its
    icons where the icon theme finds them (unless the package has put them in the system
    already). They ship inside Tidy, so that installing it stays a matter of copying one
    file. A changed widget is picked up by Plasma at its next start."""
    places = [(DRAWER_DIR, drawer_files()), (FADE_DIR, fade_files())]
    if not os.path.exists(SYSTEM_ICON):
        places.append((ICON_DIR, icon_files()))
    for folder, files in places:
        for name, text in files.items():
            path = os.path.join(folder, name)
            try:
                with open(path) as f:
                    if f.read() == text:
                        continue
            except OSError:
                pass
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write(text)


def drawer_texts():
    """What a drawer needs to know from Tidy: how to open the settings, and its texts."""
    return {"tidyCommand": os.path.abspath(sys.argv[0]),
            "textOpen": tr("Show the hidden items"),
            "textClose": tr("Hide the items"),
            "textSettings": tr("{app} settings…").format(app=APP_NAME),
            "textPaused": tr("Paused. Click to resume"),
            "uiTexts": json.dumps({text: tr(text) for text in DRAWER_PAGE_TEXTS})}


def stored(settings, key, kind=dict):
    """A setting that holds a table or a list, as that. Empty when it is not there or cannot
    be read: a broken note must never stop Tidy."""
    try:
        found = json.loads(settings.value(key, "") or "null")
    except (ValueError, TypeError):
        return kind()
    return found if isinstance(found, kind) else kind()


def drawer_value(key, raw):
    """A drawer setting as read from Plasma (always text) in the type of its default."""
    default = DRAWER_DEFAULTS[key]
    if raw is None or raw == "":
        return list(default) if isinstance(default, list) else default
    if isinstance(default, bool):
        return raw if isinstance(raw, bool) else str(raw).lower() == "true"
    if isinstance(default, int):
        try:
            return int(float(raw))
        except ValueError:
            return default
    if isinstance(default, list):
        return [str(i) for i in raw] if isinstance(raw, list) else [
            i for i in str(raw).split(",") if i]
    return str(raw)
