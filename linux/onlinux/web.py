# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.

"""Web pages as Linda reads them: through AT-SPI, where NVDA on Windows has IAccessible2 or UI Automation.

The browsers tell the same about a page in both ways, under other names. These are the few questions the shared
modules ask of a page's objects (``formFields``, ``webRegions``, ``browserPages``, ``suggestionLists``).
"""

from __future__ import annotations

import time

#: The names the browsers give themselves in AT-SPI: Firefox (and Thunderbird), and Chromium (Chrome, Edge, Electron).
FIREFOX = "Gecko"
CHROMIUM = "Chromium"
TOOLKITS = frozenset((FIREFOX, CHROMIUM))
#: Linda's browse mode of a page, and the text of it.
MODULE = "virtualBuffers.atspi"
PAGE_CLASS = "AtSpiBuffer"
TEXT_CLASS = "AtSpiBufferTextInfo"
#: The same for ``browserPages``, which has several on Windows.
PAGE_CLASSES = ((MODULE, PAGE_CLASS),)


def pageClass():
	"""The class of Linda's browse mode of a page."""
	import importlib

	return getattr(importlib.import_module(MODULE), PAGE_CLASS)


def activatingClass():
	"""The class whose ``_activateNVDAObject`` Space and Enter call on a page."""
	return pageClass()


def textClass():
	"""The class of a page's text in Linda's browse mode (an ImportError or AttributeError where there is none)."""
	import importlib

	return getattr(importlib.import_module(MODULE), TEXT_CLASS)


def objectClass():
	"""The class of everything Linda reads through AT-SPI."""
	from NVDAObjects.AtSpi import AtSpi

	return AtSpi


def isWeb(obj) -> bool:
	"""Whether ``obj`` is something a browser shows (its pages, and its own controls)."""
	return obj is not None and getattr(obj, "toolkit", None) in TOOLKITS


def isPage(document) -> bool:
	"""Whether ``document``, a browse mode document, is a browser's page, not a PDF reader's."""
	return isWeb(getattr(document, "rootNVDAObject", None))


def attributes(obj) -> dict | None:
	"""What the page says of ``obj``, as ``IA2Attributes`` has it on Windows; None for anything but a browser's object."""
	if not isWeb(obj):
		return None
	found = getattr(obj, "atspiAttributes", None)
	return dict(found) if isinstance(found, dict) else None


def landmark(obj) -> str | None:
	"""The landmark ``obj`` is, by the page's own role or its element, or None."""
	import aria

	found = getattr(obj, "landmark", None)
	if found:
		return found
	roles = (attributes(obj) or {}).get("xml-roles", "").split()
	return roles[0] if roles and roles[0] in aria.landmarkRoles else None


def isGroup(obj) -> bool:
	"""Whether ``obj`` is a group of a page (``role="group"``), which Chromium gives as a panel."""
	from controlTypes import Role

	if obj.role == Role.GROUPING:
		return True
	return obj.role == Role.PANEL and (attributes(obj) or {}).get("xml-roles", "").split(" ")[0] == "group"


def identity(obj):
	"""What tells the element of a page that ``obj`` is, however many objects Linda makes for it, or None."""
	node = getattr(obj, "node", None)
	return getattr(node, "key", None)


def readText(field) -> str | None:
	"""What an edit field holds, "" for nothing, None where it can't be read."""
	from linuxPlatform.atspi import handler

	try:
		text = handler.client().text(field.node)
	except Exception:
		return None
	return "" if not text.strip() else text


def putText(field, text: str) -> bool:
	"""Make the field, which has the focus, hold ``text``: all that is in it is selected, and Linda types the text over it.

	No browser takes a text through AT-SPI, as Edge does on Windows: Firefox says that it did and changes nothing, and
	Chromium has no EditableText. The caller looks whether the field holds it, and has asked ``afterKeysAreUp`` before.
	"""
	try:
		from linuxPlatform import inputHook
		from linuxPlatform.atspi import client, handler

		node, there = field.node, handler.client()
		Text = client.Atspi.Text
		length = there.characterCount(node)
		if length and client.call(node, Text.get_n_selections):
			client.call(node, Text.set_selection, 0, 0, length)
		elif length:
			client.call(node, Text.add_selection, 0, length)
		if text:
			return inputHook.sendChars(text)
		if length:
			from keyboardHandler import KeyboardInputGesture

			KeyboardInputGesture.fromName("delete").send()
		return True
	except Exception as failure:
		from logHandler import log

		log.debug(f"jawsMigrator: a field did not take its text: {failure!r}")
		return False


#: Shift, Control, Alt, both Super keys, and Z, as Windows numbers them.
_KEYS = (0x10, 0x11, 0x12, 0x5B, 0x5C, 0x5A)
#: Seconds to wait for the person to let go of them, and milliseconds between two looks.
_KEYS_WAIT, _KEYS_LOOK = 3, 20
_waiting = False


def _keysHeld() -> bool:
	from linuxPlatform import inputHook

	try:
		return any(inputHook.getKeyState(key) & 0x8000 for key in _KEYS)
	except Exception:
		return False


def afterKeysAreUp(function, *arguments) -> bool:
	"""Whether ``function`` has to wait until the keys of the command that asked for it are up: with Control held, what Linda
	types would be commands to the program. It is called then. Keys that stay down for long make it nothing."""
	global _waiting
	if _waiting:
		return True
	if not _keysHeld():
		return False
	import core

	_waiting = True
	deadline = time.monotonic() + _KEYS_WAIT

	def look():
		global _waiting
		if _keysHeld() and time.monotonic() < deadline:
			core.callLater(_KEYS_LOOK, look)
			return
		_waiting = False
		if not _keysHeld():
			function(*arguments)

	core.callLater(_KEYS_LOOK, look)
	return True
