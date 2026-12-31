# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.

"""The parts of the assistant that Linda does without, and why.

Two kinds. Some belong to a Windows program or a part of Windows that does not exist here, or to an add-on that
only runs in NVDA on Windows. The others correct a fault of NVDA on Windows that Linda, which reads programs
through AT-SPI, does not have: correcting it again could only do harm.

These modules are not in the add-on for Linda at all (``linux/make_addon.py`` leaves their files out). The plugin
and its settings panel still ask for them, as on Windows, and get a stand-in that says it is not wanted and does
nothing. The settings panel hides their check boxes. The guide and the report list them with the reasons below.
"""

from __future__ import annotations

import sys
import types

WINDOWS = "It belongs to Windows"
NOT_NEEDED = "Linda does not have the fault it corrects"

_OUTLOOK = "Microsoft Outlook for Windows does not run here."
_ADDON = "add-on, which is for NVDA on Windows."

#: ``{module: (what it does, the kind of reason, the reason)}``, in the order the guide lists them.
LEFT_OFF = {
	"outlookRows": ("Outlook's message list without the message you leave", WINDOWS, _OUTLOOK),
	"outlookPages": ("Outlook messages without page and section numbers", WINDOWS, _OUTLOOK),
	"outlookPictures": ("the alternative text of pictures in Outlook messages", WINDOWS, _OUTLOOK),
	"outlookMessages": ("Outlook messages read as JAWS reads them", WINDOWS, _OUTLOOK),
	"outlookStatusBar": ("Outlook's status bar read as JAWS reads it", WINDOWS, _OUTLOOK),
	"outlookFocus": ("the focus that stays in Outlook as it opens", WINDOWS, _OUTLOOK),
	"outlookLookups": ("a part of the Outlook support", WINDOWS, _OUTLOOK),
	"unlabeledLinks": ("a part of the Outlook support", WINDOWS, _OUTLOOK),
	"driveLetters": ('drive names without the ":)" after the letter', WINDOWS, "Drives have no letters here."),
	"startupFocus": (
		"going back to your window when the screen reader starts on the taskbar", WINDOWS,
		"Windows puts the focus on the taskbar when a desktop shortcut's key starts a program. This desktop does not.",
	),
	"trayEnter": ("Enter that clicks a system tray icon with the mouse", WINDOWS, "The panel's indicators answer Enter themselves."),
	"trayChanges": ("system tray icons said when you move to them, not at each change", NOT_NEEDED, "Linda says an indicator only when it has the focus."),
	"trayList": ("the keys of the System Tray List add-on's list", WINDOWS, "It is for the System Tray List " + _ADDON),
	"edgeAnnouncements": ("the settings of the MS Edge Discard Announcements add-on", WINDOWS, "It is for the MS Edge Discard Announcements " + _ADDON),
	"documentPolling": ("Enhanced Control Support kept from reading whole documents", WINDOWS, "It is for the Enhanced Control Support " + _ADDON),
	"listBounds": ('Columns Review kept from saying "List top" and "List bottom"', WINDOWS, "It is for the Columns Review " + _ADDON),
	"profileSwitches": (
		"Columns Review and Emoticons kept from slowing down profile switches", WINDOWS,
		"It is for the Columns Review and Emoticons add-ons, which are for NVDA on Windows.",
	),
	"documentValues": ("documents kept from building their whole text at every key", WINDOWS, "It is about UI Automation, which only Windows has."),
	"typingWatch": ("notes in the log about keys that a program types late", WINDOWS, "It was made to look into Notepad in Windows 11."),
	"duckingToggle": ("audio ducking on and off", WINDOWS, "Windows lowers the sound of other programs for NVDA. Linda has no such setting."),
	"backspaceEcho": ("Backspace that says what it deletes in slow programs", NOT_NEEDED, "Linda says the deleted character when the program tells it of the change, however late."),
	"emptyAlerts": ('no word for an alert with nothing in it', NOT_NEEDED, "Linda says nothing for one."),
	"browseSentences": ("reading by sentence on web pages", NOT_NEEDED, "Linda's browse mode has sentences."),
	"innerControls": ("Space and Enter on a check box that has the real one inside it", NOT_NEEDED, "Linda activates the control through the browser."),
	"pageReady": (
		'ClassicSpeech\'s "Page ready" for pages that load before the screen reader is ready', NOT_NEEDED,
		"ClassicSpeech for Linda finds out by itself that a page has loaded.",
	),
}

#: What other modules ask of a part that is left off, besides ``wanted``, ``register`` and ``unregister``.
_NAMES = {
	"trayList": {"revealWanted": False, "REVEAL_KEY": "revealHiddenTaskbarForSystrayList"},
	"outlookMessages": {"readWanted": False, "READ_KEY": "readOutlookMessagesOnOpen", "noteForeground": None, "readWhenFocused": None},
	"startupFocus": {"isFollowing": False, "stop": None, "atStart": 0, "followUntilSettled": None, "chooseOverlay": None},
	"trayEnter": {"focusMoved": None, "chooseOverlay": None},
	"trayChanges": {"beforeNameChange": None},
	"outlookRows": {"leftBehind": False},
	"emptyAlerts": {"nothingToSay": False},
	"pageReady": {"noteLoad": None},
	"typingWatch": {"typed": None},
	"duckingToggle": {"toggle": None},
}

#: The settings panel's check boxes of these parts (gui/settingsPanel.py), which are hidden.
CHECK_BOXES = (
	"quietTray", "trayEnter", "trayList", "trayListReveal", "backFromTaskbar", "driveLetter", "backspaceSlow", "documentsUnpolled",
	"documentsNoValue", "innerChecks", "quietEmptyAlerts", "outlookLeftMessage", "outlookNoPages", "outlookPictures", "outlookAsJaws",
	"outlookReadOnOpen", "outlookStatusBar", "quietListBounds", "quickProfileSwitches", "pageReadyForEveryPage",
)

#: Commands of the plugin that go with them.
SCRIPTS = ("toggleAudioDucking",)


def _answer(value):
	return lambda *args, **kwargs: value


def _nvdaIsStarting() -> bool:
	"""Whether Linda is starting, not reloading its plugins (startupFocus has the same for NVDA on Windows)."""
	try:
		import NVDAState

		return not NVDAState._TrackNVDAInitialization.isInitializationComplete()
	except Exception:
		return False


def standIn(package: str, name: str) -> types.ModuleType:
	module = types.ModuleType(f"{package}.{name}", f"Left out in Linda: {LEFT_OFF[name][2]}")
	module.leftOff = True
	module.STATE_KEY = f"leftOff-{name}"
	module.wanted = _answer(False)
	module.register = module.unregister = _answer(None)
	for attribute, value in _NAMES.get(name, {}).items():
		setattr(module, attribute, value if attribute.isupper() else _answer(value))
	if name == "startupFocus":
		module.nvdaIsStarting = _nvdaIsStarting
	return module


def install(package: str | None = None) -> None:
	package = package or __package__.rpartition(".")[0]
	for name in LEFT_OFF:
		module = standIn(package, name)
		sys.modules[f"{package}.{name}"] = module
		if package in sys.modules:
			setattr(sys.modules[package], name, module)


def layerCommands(commands: tuple) -> tuple:
	"""The commands after Linda+Shift+J without the ones that do not exist here."""
	return tuple(command for command in commands if command[1] not in SCRIPTS)


def trimPlugin(plugin: type) -> None:
	"""Take the commands that do not exist here out of the plugin, so that Input Gestures does not offer them."""
	for name in SCRIPTS:
		if f"script_{name}" in vars(plugin):
			delattr(plugin, f"script_{name}")


def hideCheckBoxes(panel) -> None:
	for name in CHECK_BOXES:
		control = getattr(panel, name, None)
		if control is not None:
			control.Hide()


def asText() -> list:
	"""One line for each part, for the report."""
	return [f"{what[0].upper()}{what[1:]}: {reason}" for name, (what, _kind, reason) in LEFT_OFF.items() if name not in ("outlookLookups", "unlabeledLinks")]
