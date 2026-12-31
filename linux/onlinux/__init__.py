# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.

"""What the assistant does in another way on Linux, inside Linda, the screen reader of Sona Linux.

Linda is NVDA's own source brought to Linux, so most of the assistant runs in it as it is. The shared source
comes here only where ``system.LINUX`` is true:

- ``windowsFiles`` and ``source``: the JAWS settings come from the person's Windows drive, a folder or a zip file;
- ``sourcePage``: the assistant's first step, where the person chooses that place;
- ``eloquence``: JAWS's Eloquence voices as the voices of OpenEVV, Linda's voice of that kind;
- ``leftOff``: the parts that belong to Windows or its programs, which are neither loaded nor offered;
- ``notHere``: JAWS settings and commands whose equivalent only NVDA on Windows has, which the report lists;
- ``addonsHere``: ClassicSpeech, which is a package of its own here, and the add-ons there are only for NVDA on Windows;
- ``desktop``: files, folders, programs and their versions, as this desktop knows them;
- ``notifications``: the desktop's notifications, for the notification history;
- ``labels``: names for the controls of the assistant's windows, which GTK gives in another way than Windows;
- ``keys``: the keys that Linda must hold back from a program, because the assistant decides about them as they are pressed;
- ``web``: the reading of web pages through AT-SPI, where the shared modules read IAccessible2 on Windows.
"""

from __future__ import annotations


def prepare() -> None:
	"""Before the plugin loads its modules: put a stand-in in the place of each part that does not exist here."""
	from . import leftOff

	leftOff.install()
