# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.

"""The assistant's first step on Linux: where the JAWS settings are.

It lists the JAWS settings of every Windows user on the Windows drives that are open on this computer, and the copy made
the last time. A folder or a zip file copied from Windows is chosen with the two buttons. Next copies what is chosen into
Linda's settings folder (see windowsFiles), and the other steps read that copy.
"""

from __future__ import annotations

import os
import threading

import wx

from .. import debugLog, jawsDetect, nvdaEnv
from ..gui.common import TITLE, enableWithLabel, messageBox, readOnlyText, speak
from ..gui.wizard import Page
from . import windowsFiles

#: The longest the assistant waits for the drives as it opens, in seconds: one that sleeps or is broken can take long.
LONGEST_LOOK = 15

INTRODUCTION = (
	"There is no JAWS for Linux, so your settings come from Windows. They are only read there. A copy of them goes into "
	"Linda's settings folder."
)
#: How to get at the settings, for the text of the step.
HOW = (
	"If Windows is on this computer or on a drive you can connect: open that drive in the file manager, so that its folders "
	"are shown. Then come back here and press Look again.\n\n"
	"If Windows is on another computer: make a new folder there, on a USB drive for example. In it, make two folders, AppData "
	"and ProgramData. Press Windows+R, type %APPDATA% and press Enter. Copy the folder Freedom Scientific from there into your "
	"folder AppData. Press Windows+R again, type %PROGRAMDATA% and press Enter. Copy the folder Freedom Scientific from there "
	"into your folder ProgramData. Bring the new folder here, as it is or as a zip file, and press Choose a folder or Choose a "
	"zip file.\n\n"
	"The guide says more: Linda menu, Tools, JAWS Migration Assistant, Help."
)

WELCOME = (
	"The JAWS Migration Assistant is ready.\n\n{description}\n\n"
	"It brings your JAWS settings, voices, sounds and keystrokes from Windows into Linda. It reads them from your Windows drive, "
	"or from a folder or zip file that you copied from Windows. Do you want to start now? Nothing changes until you confirm on "
	"the last step, and Linda's settings are backed up first.\n\n"
	"You can also start later from the Linda menu, Tools, JAWS Migration Assistant."
)
NO_SETTINGS = (
	"There are no JAWS settings here yet. Open the JAWS Migration Assistant first, from the Linda menu, Tools. Its first step "
	"asks where your JAWS settings are."
)


def welcome(description: str) -> bool:
	"""Once after the add-on came into Linda: whether to start now."""
	return messageBox(WELCOME.format(description=description), TITLE, wx.YES | wx.NO | wx.ICON_QUESTION) == wx.YES


class Found:
	"""What there is to choose from."""

	def __init__(self):
		self.places: list = []
		#: Windows drives without JAWS settings.
		self.without: list = []
		self.slow = False


def look() -> Found:
	"""The copy made the last time and the Windows drives. Waits for the drives, but not without end."""
	found = Found()
	copy = windowsFiles.copyAsPlace(nvdaEnv.addonDataDir())
	if copy is not None:
		found.places.append(copy)
	drives: list = []

	def work():
		try:
			drives.extend(windowsFiles.drives())
		except Exception:
			debugLog.error("the Windows drives could not be looked at")

	thread = threading.Thread(target=work, name="jawsMigratorDrives", daemon=True)
	thread.start()
	thread.join(LONGEST_LOOK)
	found.slow = thread.is_alive()
	for folder, places in list(drives):
		found.places.extend(places)
		if not places:
			found.without.append(folder)
	return found


class PlacePage(Page):
	title = "Where your JAWS settings are"

	def build(self, parent):
		self.places = []
		self.text(INTRODUCTION, spoken=True)
		self.list = self.labeled("&JAWS settings found:", wx.ListBox, size=(640, 120))
		self.about = self.labeled("&How to get your JAWS settings here:", readOnlyText, size=(640, 200), proportion=1)
		row = wx.BoxSizer(wx.HORIZONTAL)
		for label, action in (("Look a&gain", self._lookAgain), ("Choose a &folder...", self._chooseFolder), ("Choose a &zip file...", self._chooseZip)):
			button = wx.Button(parent, label=label)
			button.Bind(wx.EVT_BUTTON, action)
			row.Add(button, flag=wx.RIGHT, border=6)
		self.box.Add(row, flag=wx.TOP, border=6)
		self._show(look())

	# -- what is listed ------------------------------------------------------------------

	def _show(self, found: Found) -> None:
		self._fill(found.places)
		lines = []
		if found.slow:
			lines.append("A drive did not answer yet. Press Look again in a while.")
		for folder in found.without:
			lines.append(f"There are no JAWS settings on the Windows drive {folder}.")
		if not found.places and not found.without and not found.slow:
			lines.append("No Windows drive is open on this computer.")
		self.about.SetValue("\n\n".join([*lines, HOW]))
		self.about.SetInsertionPoint(0)

	def _fill(self, places: list) -> None:
		self.places = places
		self.list.Set([place.describe() for place in places])
		if places:
			self.list.SetSelection(0)
		enableWithLabel(self.list, bool(places))

	def _add(self, places: list) -> None:
		"""Places from a chosen folder or zip file go to the top."""
		descriptions = {place.describe() for place in places}
		self._fill(places + [place for place in self.places if place.describe() not in descriptions])
		speak(f"{len(places)} found. {places[0].describe()}" if len(places) > 1 else f"Found: {places[0].describe()}")
		self.focus()

	def focus(self):
		if self.places:
			self.list.SetFocus()
		else:
			self.about.SetFocus()
			self.about.SetInsertionPoint(0)

	# -- the buttons ---------------------------------------------------------------------

	def _lookAgain(self, event):
		if self.wizard.busy:
			return
		speak("Looking for Windows drives")
		self._show(look())
		speak(f"{len(self.places)} found" if self.places else "No JAWS settings were found")
		self.focus()

	def _chooseFolder(self, event):
		if self.wizard.busy:
			return
		# GTK starts without a folder otherwise, with the ones used lately, and then Enter does nothing after a typed place.
		with wx.DirDialog(self.wizard, "Choose the folder with your JAWS settings", os.path.expanduser("~"), wx.DD_DIR_MUST_EXIST) as dialog:
			path = dialog.GetPath() if dialog.ShowModal() == wx.ID_OK else ""
		if path:
			self._search(lambda: windowsFiles.placesInFolder(path))

	def _chooseZip(self, event):
		if self.wizard.busy:
			return
		with wx.FileDialog(
			self.wizard, "Choose the zip file with your JAWS settings", os.path.expanduser("~"), wildcard="Zip files (*.zip)|*.zip;*.ZIP|All files|*",
			style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST,
		) as dialog:
			path = dialog.GetPath() if dialog.ShowModal() == wx.ID_OK else ""
		if path:
			self._search(lambda: windowsFiles.placesInZip(path))

	def _search(self, work) -> None:
		speak("Looking for JAWS settings there")
		self._inBackground(work, self._searched)

	def _searched(self, outcome) -> None:
		if isinstance(outcome, Exception):
			messageBox(str(outcome), TITLE, wx.OK | wx.ICON_ERROR, self.wizard)
			self.focus()
		else:
			self._add(outcome)

	def _inBackground(self, work, done) -> None:
		"""Do ``work`` in a thread, with the buttons off, then ``done`` with what it returned or raised."""
		self.wizard._setBusy(True)

		def finish(outcome):
			self.wizard._setBusy(False)
			self.wizard.backButton.Disable()
			done(outcome)

		def target():
			try:
				outcome = work()
			except windowsFiles.SourceError as error:
				outcome = error
			except Exception as error:
				debugLog.error("the JAWS settings could not be read")
				outcome = error
			wx.CallAfter(finish, outcome)

		threading.Thread(target=target, name="jawsMigratorPlace", daemon=True).start()

	# -- Next ------------------------------------------------------------------------------

	def useChosen(self) -> None:
		"""Copy the chosen settings and go on to the system check."""
		index = self.list.GetSelection()
		if not 0 <= index < len(self.places):
			messageBox(
				"No JAWS settings are chosen. Press Look again, Choose a folder or Choose a zip file. The text of this step says how to "
				"get your JAWS settings here.",
				TITLE, wx.OK | wx.ICON_INFORMATION, self.wizard,
			)
			self.focus()
			return
		place = self.places[index]
		if place.kind == windowsFiles.COPY:
			self._goOn()
			return
		speak("Copying your JAWS settings into Linda's settings folder")
		dataDir = nvdaEnv.addonDataDir()
		self._inBackground(lambda: windowsFiles.copy(place, dataDir, lambda message: wx.CallAfter(speak, message)), self._copied)

	def _copied(self, outcome) -> None:
		if isinstance(outcome, Exception):
			messageBox(f"The JAWS settings were not copied, and nothing was changed: {outcome}", TITLE, wx.OK | wx.ICON_ERROR, self.wizard)
			self.focus()
			return
		debugLog.note(f"copied {outcome.get('files')} JAWS files from {outcome.get('kind')} {outcome.get('path')}; left out: {outcome.get('skipped')}")
		self._goOn()

	def _goOn(self) -> None:
		wizard = self.wizard
		facts = wizard.facts
		# The same facts, which the plugin keeps for a while, with the JAWS settings there are now.
		facts.appData = jawsDetect.appDataFolder()
		facts.jaws = jawsDetect.findJawsInstallations()
		facts.leasey = jawsDetect.detectLeasey(facts.jaws)
		wizard.plan = None
		wizard.systemPage.factsChanged()
		wizard._show(wizard.pages.index(wizard.systemPage))
