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

#: GTK has shown a window's controls by then, in milliseconds.
SHOWN_AFTER = 300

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
			for label, control in _pairs(window):
				ownGui._labelControl(label, control)
			ownGui._repairLabels(window)
			_nameTextBoxes(ownGui, window)
	except Exception:
		_failure()


def _nameTextBoxes(ownGui, window) -> None:
	"""Linda names each box of text to read after the group around it, as its own windows have no label for one. The
	assistant's have a label, so that is the name."""
	import wx

	gtk, waiting = ownGui._gtkCalls(), [window]
	while waiting:
		for child in waiting.pop().GetChildren():
			waiting.append(child)
			control = getattr(child, "_lindaControl", lambda: None)()
			if isinstance(control, wx.TextCtrl) and control.HasFlag(wx.TE_READONLY) and isinstance(control.GetParent(), wx.StaticBox):
				gtk.setAccessibleName(gtk.control(ownGui._widget(control)), child.GetLabelText().rstrip(": "))


def _pairs(window) -> list:
	"""Each label with an access key, and the control made after it, that are not paired yet. Otherwise the key goes to
	the frame around a list or a box of several lines, where the arrow keys do nothing."""
	import wx

	found, waiting = [], [window]
	while waiting:
		for child in waiting.pop().GetChildren():
			waiting.append(child)
			if isinstance(child, wx.StaticText) and "&" in child.GetLabel().replace("&&", "") and not hasattr(child, "_lindaControl"):
				control = child.GetNextSibling()
				if control is not None and not isinstance(control, (wx.StaticText, wx.StaticBox, wx.StaticLine)):
					found.append((child, control))
	return found


def watch(window) -> None:
	"""Name the controls of a window now, once GTK has shown them, and whenever the window comes to the front."""
	import wx

	name(window)
	# wxPython pairs the labels again as GTK first shows a control, which happens only after this.
	for later in (1, SHOWN_AFTER):
		wx.CallLater(later, name, window)
	if getattr(window, "_namesItsControls", False):
		return
	window._namesItsControls = True

	def onActivate(event):
		event.Skip()
		if event.GetActive():
			name(window)
			wx.CallAfter(name, window)

	window.Bind(wx.EVT_ACTIVATE, onActivate)


def _failure() -> None:
	global _failed
	if _failed:
		return
	_failed = True
	from .. import debugLog

	debugLog.error("the controls of a window could not be named for Linda")
