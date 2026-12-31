# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.

"""Keys that are for the assistant and not for the program that has the keyboard.

On Windows NVDA is asked about every key before a program gets it. On Linux Linda holds back only the keys that it knows
beforehand to have a command, by their names in the ``__gestures`` of a class or bound to it later
(``linuxPlatform/inputHook.py``); any other key goes to Linda and to the program at once. So the two parts of the assistant
that decide about a key as it is pressed name their keys here.
"""

from __future__ import annotations

#: The keys that write something or do something in a program.
_CHARACTERS = "abcdefghijklmnopqrstuvwxyz0123456789-=[];'`\\,./"
_NAMED = (
	"space", "enter", "numpadEnter", "tab", "backspace", "delete", "escape", "upArrow", "downArrow", "leftArrow", "rightArrow",
	"home", "end", "pageUp", "pageDown", "applications", *(f"f{number}" for number in range(1, 13)),
)
_MODIFIERS = ("", "shift+", "control+")


def everyKey(script: str) -> dict:
	"""``{gesture: script}`` for the keys a person may press after the assistant's layer key."""
	return {f"kb:{modifier}{key}": script for modifier in _MODIFIERS for key in (*_CHARACTERS, *_NAMED)}


def keepFromPage(cls, keys):
	"""Have Linda ask about ``keys`` before the page gets them, while an object of ``cls`` has the focus.

	What the key does is decided as on Windows, by the global plugin and by ``cls`` itself. Where they have nothing for it,
	Linda goes on as if the key were not named here, and the page gets it.
	"""

	def script_heldBack(self, gesture):
		gesture.send()

	getScript = cls.getScript

	def withoutHeldBack(self, gesture):
		found = getScript(self, gesture)
		return None if getattr(found, "__func__", found) is script_heldBack else found

	cls.script_heldBack = script_heldBack
	cls.getScript = withoutHeldBack
	setattr(cls, f"_{cls.__name__}__gestures", {f"kb:{key}": "heldBack" for key in keys})
	cls.keepsGesturesFromApplication = True
	return cls
