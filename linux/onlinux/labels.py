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
			pairs = _pairs(window)
			for label, control in pairs:
				ownGui._labelControl(label, control)
			_repair(ownGui, window, pairs)
	except Exception:
		_failure()


def _repair(ownGui, window, pairs) -> None:
	"""What Linda does in its own windows (``ownGui._repairLabels``), but for a box of text to read: Linda names each one after
	the group around it, as its own have no label. The assistant's have one, so that is the name."""
	import wx

	gtk, waiting, texts, named = ownGui._gtkCalls(), [window], [], set()
	controls = {ownGui._widget(label): control for label, control in pairs}
	while waiting:
		for child in waiting.pop().GetChildren():
			waiting.append(child)
			if isinstance(child, wx.TextCtrl) and child.HasFlag(wx.TE_READONLY) and isinstance(child.GetParent(), wx.StaticBox):
				texts.append(child)
			if not isinstance(child, wx.StaticText) or not gtk.isLabel(ownGui._widget(child)):
				continue
			label = ownGui._widget(child)
			control = controls.get(label)
			if control:
				inner = gtk.control(ownGui._widget(control))
				gtk.setMnemonicWidget(label, inner)
				if isinstance(control, wx.TextCtrl) and control.HasFlag(wx.TE_READONLY):
					gtk.setAccessibleName(inner, child.GetLabelText().rstrip(": "))
					named.add(inner)
			elif gtk.mnemonicWidget(label):
				paired = gtk.mnemonicWidget(label)
				inner = gtk.control(paired)
				if inner != paired:
					gtk.setLabel(label, inner)
	for text in texts:
		inner = gtk.control(ownGui._widget(text))
		if inner not in named:
			gtk.setAccessibleName(inner, text.GetParent().GetLabelText())


def _pairs(window) -> list:
	"""Each label with an access key, and the control it is for, which was made after it. Otherwise the key goes to the
	frame around a list or a box of several lines, where the arrow keys do nothing.

	They are looked for each time. What Linda notes on a label is lost where wxPython makes a new object for the same label,
	as it does inside the group around each step.
	"""
	import wx

	found, waiting = [], [window]
	while waiting:
		for child in waiting.pop().GetChildren():
			waiting.append(child)
			if isinstance(child, wx.StaticText) and "&" in child.GetLabel().replace("&&", ""):
				control = getattr(child, "_lindaControl", lambda: None)() or child.GetNextSibling()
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


def sayTree(tree) -> None:
	"""Have Linda say the row of ``tree`` that the focus is on, as a window opens with the focus in it.

	GTK tells of the focus before wxPython knows of it. Linda takes the tree for an empty frame then, and says nothing for
	it, nor for the arrow keys, until the focus comes to the tree again.
	"""
	import wx

	def look():
		try:
			import api
			import eventHandler
			from linuxPlatform import ownGui

			if not tree or ownGui.focusedTree() is not tree or hasattr(api.getFocusObject(), "presentWxTreeChange"):
				return
			focus = api.getDesktopObject().objectWithFocus()
			if focus is not None:
				eventHandler.queueEvent("gainFocus", focus)
		except Exception:
			_failure()

	for later in (SHOWN_AFTER, 3 * SHOWN_AFTER):
		wx.CallLater(later, look)


def _failure() -> None:
	global _failed
	if _failed:
		return
	_failed = True
	from .. import debugLog

	debugLog.error("the controls of a window could not be named for Linda")
