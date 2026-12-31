# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.

"""Names for the controls of the assistant's windows.

Windows names a control after the static text before it. On Linux wxPython gives that text to the frame around a list
or a box of several lines, and the list or box itself has no name. Linda mends this in its own windows
(``linuxPlatform/ownGui.py``), and the assistant's are mended the same way: when a window is made, each time it comes
to the front, and each time a step of the assistant is shown, as wxPython pairs the names again when it first shows a
control.
"""

from __future__ import annotations

_failed = False


def pair(label, control) -> None:
	"""``label`` is the name of ``control``, also after wxPython has paired the controls again."""
	try:
		from linuxPlatform import ownGui

		ownGui._labelControl(label, control)
	except Exception:
		_failure()


def name(window) -> None:
	"""Give the controls of ``window`` their names again."""
	try:
		from linuxPlatform import ownGui

		if window:
			ownGui._repairLabels(window)
	except Exception:
		_failure()


def watch(window) -> None:
	"""Name the controls of a window now and whenever it comes to the front."""
	import wx

	name(window)

	def onActivate(event):
		event.Skip()
		if event.GetActive():
			name(window)

	window.Bind(wx.EVT_ACTIVATE, onActivate)


def _failure() -> None:
	global _failed
	if _failed:
		return
	_failed = True
	from .. import debugLog

	debugLog.error("the controls of a window could not be named for Linda")
