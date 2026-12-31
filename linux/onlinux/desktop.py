# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.

"""This computer as its desktop knows it: the system's name, files and folders, programs and their versions."""

from __future__ import annotations

import configparser
import os
import re

#: What NixOS and other systems put around a program's own name.
_WRAPPED = re.compile(r"^\.(?P<name>.+?)-wrapped_*$")
#: Programs whose file has another name than the command that starts them.
_COMMANDS = {"soffice.bin": "libreoffice", "soffice": "libreoffice"}

#: ``{command: (its program's name, how many words its command line has)}``, read once.
_titles: dict | None = None


def _osRelease() -> dict:
	try:
		from linuxPlatform.resourceMonitor import system

		return system.readOsRelease()
	except Exception:
		pass
	try:
		import platform

		return platform.freedesktop_os_release()
	except OSError:
		return {}


def systemDescription() -> str:
	"""The name of the system, such as "Sona Linux 26.11", in the place of the version of Windows."""
	release = _osRelease()
	name = release.get("PRETTY_NAME") or " ".join(part for part in (release.get("NAME"), release.get("VERSION")) if part)
	return name or "Linux"


def systemDetails() -> str:
	"""The system with its architecture, kernel and desktop, for the version details."""
	try:
		from linuxPlatform.resourceMonitor import system

		return system.getOsInfo().rstrip(".")
	except Exception:
		return f"{systemDescription()} ({os.uname().machine}), kernel {os.uname().release}"


def openFile(path: str) -> bool:
	"""Open a file or folder with the program the desktop has for it."""
	if not os.path.exists(path):
		return False
	try:
		from linuxPlatform import files

		files.startfile(path)
		return True
	except Exception:
		from .. import debugLog

		debugLog.error(f"could not open {path}")
		return False


def documentsFolder() -> str:
	"""The person's own folder for documents, whatever its name in their language, or their home folder."""
	home = os.path.expanduser("~")
	try:
		from gi.repository import GLib

		path = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS)
		if path and os.path.isdir(path):
			return path
	except Exception:
		pass
	path = os.path.join(home, "Documents")
	return path if os.path.isdir(path) else home


# -- programs ------------------------------------------------------------------------------------------


def _applicationFolders() -> list:
	home = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
	folders = [home, *(os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")]
	return [os.path.join(folder, "applications") for folder in folders if folder]


def _commandOf(line: str) -> tuple[str, int]:
	"""The command a menu entry runs, without its folder, and how many words the entry's line has."""
	words = [word.strip('"') for word in line.split() if not word.startswith("%")]
	while words and (words[0] == "env" or re.match(r"^\w+=", words[0])):
		words.pop(0)
	return (os.path.basename(words[0]).lower(), len(words)) if words else ("", 0)


def readTitles(folders: list | None = None) -> dict:
	"""``{command: (name, words)}`` from the desktop's menu entries: the plainest entry of each command names it, so that
	LibreOffice is "LibreOffice" and not "LibreOffice Writer"."""
	result: dict = {}
	for folder in _applicationFolders() if folders is None else folders:
		try:
			names = sorted(os.listdir(folder))
		except OSError:
			continue
		for name in names:
			if not name.endswith(".desktop"):
				continue
			parser = configparser.ConfigParser(interpolation=None, strict=False, delimiters=("=",), comment_prefixes=("#",))
			parser.optionxform = str
			try:
				with open(os.path.join(folder, name), encoding="utf-8") as stream:
					parser.read_file(stream)
				entry = parser["Desktop Entry"]
			except (OSError, KeyError, ValueError, configparser.Error):
				continue
			title = entry.get("Name", "").strip()
			command, words = _commandOf(entry.get("Exec", ""))
			if entry.get("Type", "Application") != "Application" or not title or not command:
				continue
			if command not in result or words < result[command][1]:
				result[command] = (title, words)
	return result


def programTitle(name: str) -> str:
	"""What the desktop's menu calls the program with the file name ``name``, or ``name``."""
	global _titles
	if _titles is None:
		_titles = readTitles()
	match = _WRAPPED.match(name)
	command = (match.group("name") if match else name).lower()
	for candidate in (command, _COMMANDS.get(command, ""), re.sub(r"[.-]bin$", "", command)):
		if candidate in _titles:
			return _titles[candidate][0]
	return match.group("name") if match else name


def isTrayIcon(obj) -> bool:
	"""Whether ``obj`` is an icon in MATE's panel, where the programs' icons and the indicators are: in the panel itself or
	in one of its applets, each a program of its own. The clock and the open windows there are toggle buttons."""
	from controlTypes import Role

	if obj.role == Role.TOGGLEBUTTON:
		return False
	name = str(obj.appModule.appName or "").lower()
	match = _WRAPPED.match(name)
	name = match.group("name") if match else name
	return name == "mate-panel" or "-applet" in name


def isSwitcherItem(obj) -> bool:
	"""Whether ``obj`` is a line of Sona's window switcher (sona-switch), the list that Alt+Tab opens. Its names are in English
	in every language."""
	import api

	parent = obj.parent
	return parent is not None and parent.name == "Open windows" and api.getForegroundObject().name == "Windows"


def isLinda(appModule) -> bool:
	try:
		import globalVars

		return appModule.processID == globalVars.appPid
	except Exception:
		return False


def productInfo(appModule) -> tuple[str, str]:
	"""A program's name, as the desktop's menu has it, and its version, as Linda reads it from the program's package."""
	if isLinda(appModule):
		import buildVersion

		return "Linda", str(buildVersion.version)
	name, version = str(appModule.productName or ""), str(appModule.productVersion or "")
	return programTitle(name or str(appModule.appName or "")), version


#: How Linda knows a program whose JAWS settings go by the name of its Windows file (appModule.appName).
SAME_PROGRAMS = {
	"chrome": ("chrome", "chromium"),
	"soffice": ("soffice", "soffice.bin"),
	"soffice.bin": ("soffice.bin",),
}


def namesHere(names: list) -> list:
	"""The programs' names on Windows, with the names the same programs have here."""
	result: list = []
	for name in names:
		result.extend(here for here in SAME_PROGRAMS.get(name, (name,)) if here not in result)
	return result


#: Parts of Windows that have JAWS settings of their own: libraries, not programs. On Windows the assistant looks for
#: the file in the system's folder.
WINDOWS_LIBRARIES = frozenset({
	"actioncenter", "comctl32", "comdlg32", "credui", "directui", "duser", "dui70", "explorerframe", "ieframe", "inetcpl", "mshtml", "msctls",
	"netplwiz", "oleacc", "pngfilt", "propsys", "riched20", "riched32", "msftedit", "shdocvw", "shell32", "shlwapi", "themeui", "uxtheme",
	"user32", "windowsudk", "windows.ui.xaml", "wininet", "winui", "wmp", "wmploc",
})
