# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.
"""The JAWS Migration Assistant in a real, running Linda, worked by keyboard alone, with what Linda says at each step.

The JAWS settings are made up (madeUpJaws.py). Every line of the output that starts with a key shows what Linda said after it.
A thing that was not said is noted, and the test goes on and fails at its end, so that one run shows everything that is wrong.
"""

import contextlib
import json
import os
import re
import subprocess
import time
import zipfile
from pathlib import Path

import harness
import madeUpJaws
import pytest
from desktopSession import readClipboard
from lindaRig import ADDON, Session, configFolder, plain

pytestmark = pytest.mark.rigSession("x11")

#: Linda's keys are Insert's; web pages say "browse mode" in words, not with a sound.
DESKTOP = "[keyboard]\nNVDAModifierKeys = 6\nkeyboardLayout = desktop\n[virtualBuffers]\npassThroughAudioIndication = False\n"
TITLE = "JAWS Migration Assistant"
#: Eloquence's Shelley, as versions of OpenEVV call her voice.
SHELLEY = ("Shelley", "Adult Female 1")
LAYER = "Insert+shift+j"
#: ClassicSpeech for Linda, from its own package, for the test of both together.
CLASSIC_SPEECH = os.environ.get("CLASSIC_SPEECH", "")
PROJECT = Path(os.environ.get("JAWSMIGRATOR_PAGES", Path(__file__).resolve().parent / "pages"))


def asSaid(text):
	"""Words as they are written, as Linda says them: a name such as ClassicSpeech in two parts, no quotation marks."""
	return plain(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text).replace('"', ""))


def state(**settings):
	"""The assistant's own notes, so that it does not ask on its own whether to start."""
	return {"jawsMigrator/state.json": json.dumps({"welcomeShown": True, **settings})}


class Person(Session):
	"""Somebody at the keyboard, and what was not as it should be."""

	def __init__(self, *arguments, **options):
		self.wrong = []
		super().__init__(*arguments, **options)

	def check(self, true, message):
		if not true:
			print(f"!!!!! {message}", flush=True)
			self.wrong.append(str(message))
		return bool(true)

	def do(self, *chords, first=None, wait=1.0, timeout=20):
		"""Press keys and print what was said. first: words that must come, in this order, within the time."""
		mark = self.mark()
		self.press(*chords)
		return self.after(mark, ", ".join(chords), first, wait, timeout)

	def after(self, mark, what, first=None, wait=1.0, timeout=20):
		if first:
			parts = (first,) if isinstance(first, str) else first
			with contextlib.suppress(AssertionError):
				self.heard(*map(asSaid, parts), since=mark, timeout=timeout)
		said = self.quiet(mark, wait)
		print(f"{what}: {said}", flush=True)
		text = plain(" | ".join(said))
		if first:
			at = 0
			for part in parts:
				at = text.find(asSaid(part), at) + 1
				if not self.check(at, f"{what}: not said: {part!r}. Said: {said}"):
					break
		return text

	def layer(self, *chords, **options):
		"""Linda+Shift+J, then a key."""
		mark = self.mark()
		self.press(LAYER)
		self.quiet(mark, 0.3)
		self.check(self.beeps(mark) or self.soundFiles(mark), f"{LAYER} makes no sound")
		return self.do(*chords, **options)

	def type(self, text):
		keys = {" ": "space", "/": "slash", ".": "period", "-": "minus"}
		for character in text:
			if character in "#_":
				self.press({"#": "shift+3", "_": "shift+minus"}[character], gap=0.05)
			elif character.isupper():
				self.press("shift+" + character.lower(), gap=0.05)
			else:
				self.press(keys.get(character, character), gap=0.05)

	def tour(self, *names, most=25):
		"""Tab through every control of a window, until the first one comes again. names: what must be among them."""
		heard = []
		for _ in range(most):
			said = self.do("Tab", wait=0.7)
			if said in heard:
				break
			heard.append(said)
		for name in names:
			self.check(any(asSaid(name) in said for said in heard), f"Tab does not come to {name!r}: {heard}")
		self.check(all(heard), f"a control is silent: {heard}")
		return heard

	def come(self, words, most=25):
		"""Press Tab until it says the words."""
		for _ in range(most):
			if asSaid(words) in self.do("Tab", wait=0.7):
				return
		self.check(False, f"Tab does not come to {words!r}")

	def window(self):
		return self.run("import api\nresult = [api.getForegroundObject().name, api.getFocusObject().name]")

	def texts(self):
		"""What stands in the boxes of the window that is open."""
		return self.run("""
			import wx
			result = []
			def look(window):
				for child in window.GetChildren():
					if isinstance(child, wx.TextCtrl) and child.IsShownOnScreen():
						result.append(child.GetValue())
					look(child)
			for window in wx.GetTopLevelWindows():
				if window.IsShown():
					look(window)
		""")

	def saved(self):
		return json.loads((self.settings / "jawsMigrator" / "state.json").read_text(encoding="utf-8"))

	def restart(self, key):
		"""Press the button that starts Linda again, and wait for the new Linda, which is stopped then."""
		mark = self.mark()
		self.press(key)
		self.check(self.nvda.waitForExit(60) == 0, "Linda did not end")
		deadline = time.monotonic() + 90
		while "linda is ready" not in plain(" | ".join(self.speech(mark))) and time.monotonic() < deadline:
			time.sleep(0.5)
		time.sleep(3)
		print(f"{key}, and Linda starts again:", self.speech(mark))
		self.check("linda is ready" in plain(" | ".join(self.speech(mark))), "Linda did not come again")
		harness.stopRunningCopy()
		self.restarted = True

	def finish(self, *, allowed=(), last=True):
		"""End this Linda. Not the last one of a test: what was not as it should be is told by the next, at its end."""
		self.notes()
		if getattr(self, "restarted", False):
			self.nvda.assertClean(logNames=("nvda-old.log", "nvda.log"))
		else:
			self.end(allowed=allowed)
		assert not (last and self.wrong), "\n".join(["What was not as it should be:", *self.wrong])

	def notes(self):
		"""What the assistant wrote into Linda's log."""
		lines = self.log.splitlines()
		found = [lines[index + 1] for index, line in enumerate(lines[:-1]) if "jawsMigrator" in line and " - " in line] + [line for line in lines if line.startswith("jawsMigrator:")]
		print("From the log:", *sorted({line[:300] for line in found if line.strip()}), sep="\n   ", flush=True)


def opener(folder):
	"""The rig's Linda has no xdg-open. This one writes down what it is asked to open, and opens nothing."""
	path = folder / "bin" / "xdg-open"
	if not path.exists():
		path.parent.mkdir()
		path.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" >> {folder / "opened"}\n', encoding="utf-8")
		path.chmod(0o755)
	return {"PATH": f"{path.parent}{os.pathsep}{os.environ['PATH']}"}


def opened(folder):
	"""What was opened with the desktop's own program for it, the last one."""
	path = folder / "opened"
	return path.read_text(encoding="utf-8").splitlines()[-1] if path.exists() else ""


@pytest.fixture
def start(desktop, tmp_path):
	"""start(...) gives a Person; every one of them is stopped at the end."""
	sessions = []

	def make(config=None, *, files=None, more="", addons=(ADDON,), **options):
		options["env"] = {**opener(tmp_path), **(options.get("env") or {})}
		if config is None:
			config = configFolder(tmp_path / f"config{len(sessions)}", files=state() if files is None else files, more=DESKTOP + more, addons=addons)
		sessions.append(Person(desktop, tmp_path, config, **options))
		if isinstance(config, Person):
			sessions[-1].wrong[:0] = config.wrong
		return sessions[-1]
	yield make
	for session in sessions:
		session.close()


def openAssistant(person, *, offer=True):
	"""Through the Linda menu, as the guide says."""
	person.do("Insert+n", first="Linda menu")
	person.do("t")
	person.do("j", first="Migrate JAWS settings to Linda")
	if offer:
		person.do("m", first=("Checking this computer", "ClassicSpeech is not in Linda yet", "About ClassicSpeech"), timeout=40, wait=2)
		person.tour("Don't offer this again", "Copy the command", "Continue without it")
		return person.do("alt+c", first="Where your JAWS settings are", timeout=40, wait=2)
	return person.do("m", first="Where your JAWS settings are", timeout=40, wait=2)


FILE_WINDOW = """
	import gi
	gi.require_version("Gtk", "3.0")
	from gi.repository import Gtk
	result = []
	for window in Gtk.Window.list_toplevels():
		if window.get_visible():
			row = [type(window).__name__, window.get_title()]
			if isinstance(window, Gtk.FileChooser):
				button, focus = window.get_default_widget(), window.get_focus()
				row += [button and button.get_label(), button and button.get_sensitive(), type(focus).__name__, focus.get_text() if isinstance(focus, Gtk.Entry) else None]
				row += [window.get_uris(), window.get_current_folder(), window.get_action().value_nick]
			result.append(row)
"""


def chooseFile(person, key, path):
	"""In the file dialog that key opens: type the path as a whole, and Enter."""
	person.do(key, wait=2)
	person.do("control+l", wait=0.7)
	person.do("control+a", wait=0.3)
	person.type(str(path))
	time.sleep(1)
	print(person.run(FILE_WINDOW))
	mark = person.mark()
	for _ in range(5):
		# While GTK's list of suggestions is open, Enter only closes that. A folder brings the list of what is in it.
		person.do("Return", wait=2)
		print("The window:", person.window(), person.run(FILE_WINDOW))
		if not (person.window()[0] or "").startswith("Choose the "):
			break
	else:
		person.do("alt+o", wait=2)
		print("The window:", person.window(), person.run(FILE_WINDOW))
		pytest.fail(f"the file dialog did not close: {person.window()}")
	return person.after(mark, "What was found there", "Found", timeout=30, wait=1.5)


NAMES = """
	import wx
	from linuxPlatform import ownGui
	from gi.repository import Gtk
	result = []
	def look(widget, depth=0):
		if isinstance(widget, Gtk.TextView):
			result.append([widget.get_mapped(), widget.get_accessible().get_name()])
		if isinstance(widget, Gtk.Container):
			widget.forall(look)
	for window in Gtk.Window.list_toplevels():
		if window.get_visible():
			look(window)
	def labels(window):
		for child in window.GetChildren():
			if isinstance(child, wx.StaticText) and child.IsShownOnScreen():
				result.append([child.GetLabelText()[:40], type(child.GetNextSibling()).__name__])
			labels(child)
	for window in wx.GetTopLevelWindows():
		if window.IsShown():
			labels(window)
"""


def through(person, title, key="alt+n", *, tour=True, names=()):
	wrong = len(person.wrong)
	said = person.do(key, first=title, timeout=60, wait=1.5)
	if len(person.wrong) > wrong:
		# There is no next step to go on with.
		person.finish()
	if tour:
		print(person.run(NAMES))
		person.tour("Next", "Back", "Cancel", *names)
	return said


def migrate(person, *, tour=True, profile=False, classicSpeech=False, takeKeys=False):
	"""From the first step, with the settings found, to the finished migration."""
	through(person, "System check", tour=tour, names=("System check results",))
	through(person, "Which JAWS settings", tour=tour)
	through(person, "What was found", tour=tour, names=("Found in your JAWS settings",))
	through(person, "Choose what to migrate", tour=tour, names=("Select all", "Select none"))
	through(person, "Where the JAWS settings go", tour=tour)
	if profile:
		person.do("Down", first="profile")
		# As in every GTK program, the arrow keys move and Space chooses.
		person.do("space", first="checked")
		person.tour("Profile name", "Turn the profile on every time Linda starts", "Turn the profile on when the migration finishes")
	through(person, "Voices", tour=tour, names=("JAWS voice profile in use", "voice for your JAWS voice"))
	if classicSpeech:
		through(person, "ClassicSpeech", names=("JAWS speech and sound schemes to copy", "Scheme to turn on in ClassicSpeech", "Voice Profiles", "processing settings"))
		person.do("alt+t", first="Scheme to turn on")
		person.do("Down")
		through(person, "Sound effects", names=("JAWS sounds for Linda's sounds", "Copy all 5 JAWS sounds into ClassicSpeech"))
	through(person, "Keyboard commands", tour=tour, names=("Migrate JAWS keyboard commands", "quick navigation letters", "Keystrokes that will be added"))
	if takeKeys:
		person.come("use the JAWS command instead")
		person.do("space", first="checked")
	print(*person.texts(), sep="\n")
	through(person, "Add-ons", tour=tour, names=("About these add-ons",))
	person.do("alt+n", first="Ready to migrate", timeout=60, wait=1.5)
	if tour:
		person.tour("Migrate", "Back", "Cancel")
	print(*person.texts(), sep="\n")
	person.do("alt+m", first="Finished", timeout=180, wait=2)
	print(*person.texts(), sep="\n")
	if tour:
		person.tour("Open the migration report", "Open the folder with the migration's files", "Close")


def report(person):
	(path,) = (person.settings / "jawsMigrator" / "migrations").rglob("*.html")
	return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", path.read_text(encoding="utf-8")))


VOICE = "import synthDriverHandler\nd = synthDriverHandler.getSynth()\nresult = [d.name, d.availableVoices[d.voice].displayName, d.rate, d.pitch]"


def inEffect(person, *, voice=True, takeKeys=False):
	"""What the made-up JAWS had, tried with keys in the fixture window."""
	for name in ("speech", "keyboard", "documentFormatting", "virtualBuffers"):
		print(name, person.run(f"import config\nresult = config.conf[{name!r}].dict()"))
	if voice:
		facts = person.run(VOICE)
		print("The voice:", facts)
		person.check(facts[0] == "openevv" and any(name in facts[1] for name in SHELLEY), f"JAWS's Eloquence Shelly is not Linda's: {facts}")
	person.do("alt+n", first="Name")
	person.do("control+a", wait=0.3)
	mark = person.mark()
	person.type("my ")
	person.type(madeUpJaws.WORD + " ")
	said = person.after(mark, "typed my sonaria", ("my", madeUpJaws.SAID_AS))
	person.check(re.search(r"\bs \| o \| n\b", said) is None, f"JAWS spoke typed words only, and Linda speaks characters: {said}")
	person.type("5 # 6")
	person.do("Insert+Up", first=(madeUpJaws.SAID_AS, "5", madeUpJaws.NUMBER_SIGN, "6"))
	person.do("control+shift+k", first="Fixture window")
	said = person.do("control+shift+F9")
	person.check(re.search(r"\d+:\d\d", said), f"Control+Shift+F9 does not say the time: {said}")
	# Linda has a command of its own on this one, and keeps it unless the person says otherwise.
	said = person.do("Insert+shift+F12")
	person.check(bool(re.search(r"\d+:\d\d", said)) == takeKeys, f"JAWSKey+Shift+F12: {said}")


def test_firstStart(start):
	"""A new add-on asks once whether to start."""
	person = start(files={})
	mark = 0
	person.after(mark, "Linda started", ("Linda is ready", "The JAWS Migration Assistant is ready", "Do you want to start now?"), timeout=60, wait=3)
	person.tour("Yes button", "No button")
	# Escape is no answer to a question with Yes and No, as on Windows.
	person.do("Escape", wait=1)
	person.do("alt+n", first="Fixture window", wait=2)
	person.check(person.window()[0] == "Fixture window", person.window())
	person.check(person.saved().get("welcomeShown") is True, person.saved())
	person.finish()


def test_fromAFolder(start, tmp_path):
	"""Everything, looking at every control: the folder copied from Windows, the migration, what it did, the report, and back."""
	folder = tmp_path / "copied"
	madeUpJaws.write("copy", str(folder))
	before = {path: (path.stat().st_mtime_ns, path.read_bytes()) for path in folder.rglob("*") if path.is_file()}
	person = start()
	openAssistant(person)
	person.tour("How to get your JAWS settings here", "Look again", "Choose a folder", "Choose a zip file", "Next", "Cancel")
	person.do("alt+n", first="No JAWS settings are chosen")
	person.do("Return")
	person.check("JAWS 2026" in str(chooseFile(person, "alt+f", folder)).upper(), "the folder's JAWS 2026 is not said")
	migrate(person, takeKeys=True)
	person.do("alt+f", wait=2)
	person.check("/migrations/" in opened(tmp_path), f"The folder button opened {opened(tmp_path)!r}")
	person.do("alt+p", wait=2)
	person.check(opened(tmp_path).endswith("report.html"), f"The report button opened {opened(tmp_path)!r}")
	person.check(before == {path: (path.stat().st_mtime_ns, path.read_bytes()) for path in folder.rglob("*") if path.is_file()}, "the JAWS files were changed")
	text = report(person)
	print(text)
	for words in ("MyOwnScript", "OpenEVV", "1 rules added to Linda", "Explorer Parts", "What the assistant does only on Windows", "Outlook", "Audio ducking"):
		person.check(words.lower() in text.lower(), f"the report does not have {words}")
	person.check(any(name in text for name in SHELLEY), "the report does not have the voice")
	names = re.findall(r".{0,40}NVDA(?! on Windows).{0,40}", text)
	person.check(not names, f"the report speaks of NVDA: {names[:8]}")
	person.finish(last=False)

	# Linda started again, with what came over.
	person = start(person)
	inEffect(person, takeKeys=True)
	person.layer("r", wait=3)
	person.check(opened(tmp_path).endswith("report.html"), f"R opened {opened(tmp_path)!r}")
	person.layer("i", first="JAWS 2026")
	person.layer("k", first="Press a JAWS 2026 keystroke")
	person.do("Insert+shift+F12", wait=2, first="time")
	person.layer("k")
	person.do("Insert+Next", wait=2)
	person.do("Insert+v", first=("QuickSettings", "level 2"), wait=2)
	print(person.run("import api, wx\nresult = [[one.__name__ for one in type(api.getFocusObject()).__mro__][:6], repr(wx.Window.FindFocus())]"))
	person.do("Down", first="level")
	person.do("Up", first="level")
	person.tour("Search", "What this does in Linda", "Apply", "OK", "Cancel")
	person.do("alt+e", wait=1)
	for _ in range(6):
		person.do("Down", wait=0.7)
	person.do("alt+s")
	person.type("echo")
	person.quiet(person.mark(), 1)
	person.do("alt+e", wait=1)
	person.do("Down")
	person.do("space")
	person.do("Tab")
	person.do("Tab")
	person.do("Escape", wait=2)
	print("Profiles:", *sorted(path.name for path in (person.settings / "profiles").glob("*")))
	person.do("control+a", wait=0.3)
	mark = person.mark()
	person.type("ab ")
	# The a waits behind "selection removed", and the next key cuts it off, as Linda does while a person types.
	person.after(mark, "typed ab, where Linda now says characters and words", ("b", "ab"))
	person.finish(last=False)

	# Back to Linda as it was.
	person = start(person, first="Fixture window")
	person.layer("b", first="Restore Linda settings", wait=2)
	person.tour("Restore", "Open backup folder", "Delete backup", "Close")
	person.do("alt+b")
	person.do("alt+r", first="Restore Linda's settings", wait=2)
	print(person.window())
	person.do("alt+y", timeout=60, first="Put back 2 files", wait=3)
	print(person.window())
	person.do("Escape", wait=2)
	person.finish(last=False)
	person = start(person, first="Fixture window")
	facts = person.run("import synthDriverHandler, config\nresult = [synthDriverHandler.getSynth().name, config.conf['keyboard']['speakTypedCharacters'], config.conf['keyboard']['speakTypedWords']]")
	print("After the restore:", facts)
	person.check(facts == ["transcript", 1, 0], facts)
	person.do("control+a", wait=0.3)
	mark = person.mark()
	person.type(madeUpJaws.WORD + " ")
	said = person.after(mark, "typed sonaria")
	person.check(madeUpJaws.SAID_AS not in said, f"JAWS's dictionary is still there: {said}")
	person.finish()


def test_fromAZip(start, tmp_path):
	"""The zip file, into a profile of its own."""
	path = tmp_path / "jaws.zip"
	madeUpJaws.writeZip(str(path))
	before = path.read_bytes()
	person = start(more="[speech]\nsynth = openevv\n[[openevv]]\nrate = 70\npitch = 40\n")
	mine = person.run(VOICE)
	print("The voice before:", mine)
	openAssistant(person)
	chooseFile(person, "alt+z", path)
	migrate(person, tour=False, profile=True)
	person.do("alt+c", wait=3)
	person.check(before == path.read_bytes(), "the zip file was changed")
	person.finish(last=False)
	print((person.settings / "nvda.ini").read_text(encoding="utf-8"))
	for path in sorted((person.settings / "profiles").glob("*.ini")):
		print(path.name, path.read_text(encoding="utf-8"), sep="\n")
	person = start(person)
	# The assistant turns the profile on two seconds after the start.
	for _ in range(20):
		names = person.run("import config\nresult = [profile.name for profile in config.conf.profiles]")
		if len(names) > 1:
			break
		time.sleep(0.5)
	person.check(names == [None, "JAWS settings"], f"the profile is not on: {names}")
	inEffect(person)
	person.layer("p", first="off", wait=3)
	person.check(person.run(VOICE) == mine, f"the normal voice has changed: {person.run(VOICE)}")
	person.layer("p", first="on", wait=3)
	person.check(person.run(VOICE) != mine, "the profile does not bring its voice back")
	person.finish()


def test_fromAWindowsDrive(start):
	"""A Windows drive (NTFS) that is open on this computer: the first step has it at once."""
	person = start()
	openAssistant(person)
	person.do("Tab")
	person.do("alt+j", first="Ann")
	person.do("alt+g", first="found", wait=2)
	through(person, "System check")
	print(*person.texts(), sep="\n")
	person.do("alt+b", first="Where your JAWS settings are")
	person.do("Escape", wait=2)
	# The JAWS settings are here now: single items, without the assistant.
	person.layer("o", first="settings", timeout=60, wait=3)
	person.tour("Show", "Items to import", "Select all", "Select none", "Import the selected items now", "Save and close", "Close without saving")
	person.do("alt+i")
	for _ in range(4):
		person.do("Down", wait=0.6)
	person.do("space")
	person.do("alt+n")
	person.do("Escape", wait=2)
	print(person.window())
	person.finish()


@pytest.mark.skipif(not CLASSIC_SPEECH, reason="CLASSIC_SPEECH does not name ClassicSpeech for Linda")
def test_withClassicSpeech(start, tmp_path, desktop):
	"""ClassicSpeech for Linda is there too: schemes, voice aliases and sounds come over into it."""
	folder = tmp_path / "copied"
	madeUpJaws.write("copy", str(folder))
	person = start(addons=(ADDON, Path(CLASSIC_SPEECH)))
	openAssistant(person, offer=False)
	chooseFile(person, "alt+f", folder)
	migrate(person, tour=False, classicSpeech=True)
	person.restart("alt+l")
	person.finish(last=False)
	schemes = person.settings / "ClassicSpeech" / "Schemes"
	print(*sorted(str(path.relative_to(schemes.parent)) for path in schemes.parent.rglob("*") if path.is_file()), sep="\n")
	for path in schemes.rglob("scheme.json"):
		print(path.relative_to(schemes), path.read_text(encoding="utf-8")[:3000])
	print((schemes.parent / "settings.ini").read_text(encoding="utf-8")[:4000])

	person = start(person)
	inEffect(person)
	(person.folder / "page.html").write_text(PAGE, encoding="utf-8")
	mark = person.mark()
	firefox(desktop, str(person.folder / "page.html"))
	# JAWS's setting for punctuation has the hyphen said.
	person.after(mark, "The browser", "up page", wait=3, timeout=60)
	person.do("control+Home")
	mark = person.mark()
	person.do("h")
	print([record for record in person.records(mark) if record["kind"] != "beep"])
	person.check(any("heading.wav" in name for name in person.soundFiles(mark)), f"the scheme's sound for a heading: {person.soundFiles(mark)}")
	person.layer("c", first="ClassicSpeech", wait=2)
	person.do("Return", wait=1)

	def modes(what, focus, browse):
		"""Into the field and out of it, with the sounds that tell it."""
		person.do("Escape", wait=1.5)
		person.do("control+Home")
		person.do("e", first="Name")
		mark = person.mark()
		person.do("Return", wait=2)
		entered = person.mark()
		person.do("Escape", wait=2)
		played = person.soundFiles(mark)
		print(what, played)
		person.check(any(focus in name for name in played) and any(browse in name for name in person.soundFiles(entered)), f"{what}: {played}")

	person.run("import config\nconfig.conf['virtualBuffers']['passThroughAudioIndication'] = True")
	modes("Linda's own sounds", "focusMode.wav", "browseMode.wav")
	person.layer("s", first="Play JAWS sounds in place of Linda's own sounds", wait=3)
	person.do("Return", first="JAWS sounds now play", timeout=60, wait=2)
	person.do("Return", first="page", wait=2)
	modes("JAWS's sounds", "form.wav", "boink1.wav")
	person.layer("s", first=("Restoring Linda's own sounds", "own sounds"), timeout=60, wait=3)
	person.do("Return", first="page", wait=2)
	modes("Linda's own sounds again", "focusMode.wav", "browseMode.wav")
	person.layer("a", first="Copying all JAWS sounds", wait=3)
	person.do("Return", wait=1)
	person.layer("m", first="Where your JAWS settings are", timeout=40, wait=2)
	person.do("Escape", wait=2)
	person.finish()


def test_theSettings(start):
	"""The assistant's page in Linda's settings."""
	person = start()
	person.do("Insert+n", first="Linda menu")
	person.do("p", first="Settings")
	person.do("s", wait=3)
	person.do("j", wait=2, first=TITLE)
	heard = person.tour(
		"Check for JAWS Migration Assistant updates automatically", "Say a control's type and state once", "Keep what Linda says", "Say \"Unloading Linda\"",
		"Choose which JAWS items to import", "Open Linda's Input Gestures dialog", "Restore Linda settings from a backup", most=70,
	)
	for words in ("Outlook", "tray", "ducking", "Columns Review", "Enhanced Control Support", "nvda"):
		person.check(not any(words.lower() in said.replace("nvda on windows", "").replace("nvdaremote dot com", "") for said in heard), f"{words} is on the page")
	person.do("alt+o", wait=2)
	person.finish()


def test_theLayer(start):
	"""The commands after Linda+Shift+J that need no JAWS settings."""
	person = start()
	person.do("alt+n", first="Name")
	mark = person.mark()
	person.layer("q")
	person.do("Insert+Up", first="Alice")
	person.check((220, 60) in person.beeps(mark), f"a key that is no command does not beep: {person.beeps(mark)}")
	person.check(not any("q" in said.split() for said in person.speech(mark)), "a key that is no command goes to the program")
	person.layer("F1", first=("Layer Help", "commands, after Linda"))
	print(*person.texts(), sep="\n")
	person.tour("Copy", "Close")
	person.do("Escape", first="Fixture window")
	person.layer("shift+slash", first="Layer Help")
	person.do("Escape", first="Fixture window")
	person.layer("i", first="No JAWS settings have been brought here yet")
	person.layer("k", first="There is no JAWS key map here yet")
	person.layer("v", first="Version")
	person.layer("shift+v", first="Version Details")
	person.tour("Copy", "Close")
	person.do("Escape", first="Fixture window")
	person.layer("control+v", first="Copied To Clipboard")
	print(readClipboard())
	person.layer("p", first="There is no JAWS settings profile")
	for key in "sac":
		person.layer(key, first="ClassicSpeech is not in Linda yet", wait=2)
		person.do("alt+m", first="Copied: classicspeech-linda-setup")
		person.check(readClipboard() == "classicspeech-linda-setup", readClipboard())
		person.do("alt+c", first="Fixture window")
	person.layer("r", first="There is no migration report yet", wait=2)
	person.do("Return", first="Fixture window")
	person.layer("b", first="There are no backups yet", wait=2)
	person.do("Return", first="Fixture window")
	person.layer("u", first=("Checking for JAWS Migration Assistant updates", "could not check for updates"), wait=2, timeout=60)
	person.do("Return", first="Fixture window")
	person.layer("l", first="log is saved", wait=2, timeout=60)
	saved = readClipboard()
	print(saved)
	if person.check(saved.endswith(".zip") and Path(saved).is_file(), f"no zip file {saved}"):
		with zipfile.ZipFile(saved) as archive:
			print(archive.namelist())
			person.check(any("Layer" in archive.read(name).decode("utf-8", "replace") for name in archive.namelist() if name.endswith(".log")), "Linda's log is not in the zip file")
	person.layer("o", first="There are no JAWS settings here yet", wait=2)
	person.do("Return", first="Fixture window")
	person.layer("g", first="Input Gestures", wait=3)
	person.do("Escape", wait=2)
	mark = person.mark()
	person.layer("d")
	person.check((220, 60) in person.beeps(mark), "D is no command here, and there is no sound that says so")
	person.finish(allowed=("update",))


def test_speechHistory(start):
	person = start()
	person.do("alt+n", first="Name")
	person.do("control+shift+Tab")
	person.do("alt+p")
	person.layer("h", first="Speech History", wait=2)
	for key in ("Up", "Up", "Home", "End", "shift+Up", "control+Home"):
		person.do(key, wait=0.7)
	print(person.texts())
	person.tour("Copy all", "Clear", "Close")
	person.do("Escape", first="Fixture window")
	person.layer("control+h", first="clipboard")
	print(readClipboard())
	person.check("Name" in readClipboard(), "the history is not on the clipboard")
	person.layer("shift+h", first="Speech history cleared")
	person.layer("h", wait=2)
	print(person.texts())
	person.do("Escape")
	person.finish()


def test_notifications(start):
	from test_mateDesktop import notificationDaemon

	person = start()
	daemon = subprocess.Popen(notificationDaemon(), stderr=subprocess.DEVNULL)
	try:
		time.sleep(1)
		for title, text in (("Backup finished", "All 12 files were copied."), ("Second", "Another <b>one</b>.")):
			mark = person.mark()
			subprocess.run(["notify-send", "-a", "Files", title, text], check=True)
			person.after(mark, "notify-send", title, wait=2)
		person.layer("shift+n", first="Second", wait=2)
		person.layer("n", first="Notification", wait=2)
		for key in ("Down", "Down", "Up"):
			person.do(key, wait=0.7)
		person.tour("Close")
		person.do("Escape", first="Fixture window")
		person.do("alt+n")
		person.layer("n", wait=2)
		person.do("Return", wait=2)
		print(person.window())
		person.do("Escape", "Escape", wait=1)
	finally:
		daemon.terminate()
		daemon.wait(5)
	person.finish()


def test_screenShade(start):
	person = start()
	isOn = "from screenCurtain import screenCurtain\nresult = [screenCurtain.enabled, screenCurtain.settings['enabled']]"
	person.layer("shift+F11", first="Screen curtain off")
	person.layer("F11", first=("Warning", "completely black"), wait=2)
	person.tour("Always show a warning", "Yes button", "No button")
	person.do("alt+n", first="Fixture window")
	person.check(person.run(isOn) == [False, False], "the curtain came on after No")
	person.layer("F11", first="Warning", wait=2)
	person.do("alt+y", first="Screen curtain on", wait=2)
	person.check(person.run(isOn) == [True, False], person.run(isOn))
	person.layer("shift+F11", first="Screen curtain on")
	person.layer("F11", first="Screen curtain off", wait=2)
	person.check(person.run(isOn) == [False, False], person.run(isOn))
	person.layer("control+F11", first="Warning", wait=2)
	person.do("alt+y", first="Screen curtain on", wait=2)
	person.check(person.run(isOn) == [True, True], person.run(isOn))
	person.finish(last=False)
	person = start(person)
	person.after(0, "Linda started with the curtain on", "Screen curtain on", timeout=20)
	person.layer("Print", first="Screen curtain off", wait=2)
	person.finish()


def test_remoteAccess(start):
	"""T, Control+T and Shift+T, with a relay server of Linda's own on this computer and another client at the other end."""
	from remotePeer import FOLLOWER, LEADER, RemotePeer

	port = 16845
	person = start(files=state(remoteAccessServer=f"localhost:{port}"))
	person.layer("control+t", first="Remote Access is off")
	person.run(f"""
		# beside
		import threading
		from _remoteClient.server import LocalRelayServer
		import builtins

		# Linda's own server has one key. This one takes every key, as a server on the internet does.
		class AnyKey(str):
			def __ne__(self, other):
				return False
		builtins.rigRelay = LocalRelayServer({port}, AnyKey("rigchannel"))
		threading.Thread(target=builtins.rigRelay.run, daemon=True).start()
		result = True
	""")
	person.layer("t", first=("Remote Access turned on", "The link is on the clipboard", "certificate of this server"), wait=4)
	person.do("Tab", first="Connect and do not ask again for this server")
	person.do("Return", wait=4)
	link = readClipboard()
	print(link)
	key = re.search(r"[?&]key=([^&]+)", link)[1]
	person.check(link.startswith(f"nvdaremote://localhost:{port}?") and "mode=master" in link, link)
	mark = person.mark()
	peer = RemotePeer(port, key, LEADER)
	try:
		person.after(mark, "Somebody joins, who can control this computer", wait=3)
		print("Sounds:", person.soundFiles(mark), person.beeps(mark))
		mark = person.mark()
		# Alt+N, from the other computer.
		for vk, pressed in ((0xA4, True), (0x4E, True), (0x4E, False), (0xA4, False)):
			peer.key(vk, pressed)
			time.sleep(0.1)
		person.after(mark, "Alt+N from the other computer", "Name: edit", wait=2)
		subprocess.run(["xclip", "-selection", "clipboard"], input=b"something else", check=True)
		person.layer("control+t", first="link", wait=2)
		person.check(readClipboard() == link, readClipboard())
		person.layer("t", first="Are you sure you want to disconnect", wait=2)
		person.do("alt+y", wait=3)
		person.check(not person.run("import _remoteClient\nresult = bool(_remoteClient._remoteClient and _remoteClient._remoteClient.isConnected())"), "T does not end the session")
	finally:
		peer.close()
	person.layer("control+t", first="Not connected")

	# Another computer, controlled from here.
	peer = RemotePeer(port, "rigchannel", FOLLOWER)
	try:
		subprocess.run(["xclip", "-selection", "clipboard"], input=f"nvdaremote://localhost:{port}?key=rigchannel&mode=master".encode(), check=True)
		person.layer("shift+t", first="Do you wish to control", wait=2)
		mark = peer.mark()
		person.do("alt+y", wait=4)
		print([one["type"] for one in peer.since(mark)])
		person.check(peer.since(mark, "client_joined"), "nobody came to the other computer")
		mark = person.mark()
		peer.send("speak", sequence=["Hello from the other computer"], priority=0)
		person.after(mark, "The other computer speaks", wait=2)
		person.layer("t", wait=2)
		if (person.window()[0] or "").startswith("Confirm"):
			person.do("alt+y", wait=3)
		person.layer("control+t", first="Not connected")
	finally:
		peer.close()
	person.finish(allowed=("[rR]emote",))


def test_thePanel(start, desktop):
	"""A program's icon in MATE's panel, whose name changes every two seconds: said when the person comes to it, not again."""
	person = start()
	(person.folder / "panel").mkdir()
	started = []

	def launch(name, *command):
		with open(person.folder / f"{name}.txt", "w") as log:
			started.append((name, subprocess.Popen(command, env=dict(os.environ, GSETTINGS_BACKEND="memory", XDG_CONFIG_HOME=str(person.folder / "panel")), stdout=log, stderr=log)))
	focus = "import api\nf = api.getFocusObject()\nresult = [f.appModule.appName, str(f.role), f.name]"
	try:
		launch("panel", "mate-panel", "--replace")
		launch("tray", "python3", str(Path(__file__).with_name("trayProgram.py")))
		time.sleep(12)
		found = None
		for key in ("control+alt+Tab", *["Tab"] * 3, "control+alt+Tab", *["Tab"] * 8, *["Tab", "Tab", "Right", "Left"] * 2):
			person.do(key, wait=0.6, timeout=5)
			here = person.run(focus)
			print("   ", here)
			if "Temperature" in str(here[2]):
				found = here
				break
		if person.check(found, "no way to the program's icon"):
			mark = person.mark()
			time.sleep(6)
			now = person.run(focus)
			person.check(now[2] != found[2], f"the icon's name stands still: {found} {now}")
			person.check(not person.speech(mark), f"the icon is said again and again: {person.speech(mark)}")
			person.do("Insert+Tab", first="Temperature")
			person.run("import sys\nsys.modules['globalPlugins.jawsMigrator.trayChanges'].unregister()\nresult = True")
			mark = person.mark()
			time.sleep(6)
			print("Without the assistant:", person.speech(mark))
			person.check(len(person.speech(mark)) > 1, "Linda does not say the changes, so nothing is to be mended")
	finally:
		for name, process in reversed(started):
			process.terminate()
			process.wait(10)
			print(name, (person.folder / f"{name}.txt").read_text(errors="replace")[-2000:])
	person.finish()


def test_theExit(start):
	"""Insert+Q: "Unloading Linda", where it is turned on, as JAWS says it."""
	person = start(files=state(sayUnloadingNvda=True))
	person.do("Insert+q", first=("Exit Linda", "What would you like to do?"), wait=2)
	mark = person.mark()
	person.press("Return")
	process = person.nvda.process
	deadline = time.monotonic() + 20
	while process.poll() is None and time.monotonic() < deadline:
		time.sleep(0.05)
	said = person.speech(mark)
	print("Return:", said, process.poll())
	person.check("Unloading Linda" in " ".join(said), f"not said at the end: {said}")
	person.check(process.poll() == 0, f"Linda has not ended: {process.poll()}")
	assert not person.wrong, person.wrong


def test_theFileManager(start, desktop):
	"""Coming back to Caja's files: the file without "1 of 3", as JAWS says it in File Explorer. Moving in them still says it."""
	from desktopSession import activate

	person = start()
	folder = person.folder / "docs"
	folder.mkdir()
	for name in ("apple.txt", "banana.txt", "cherry.txt"):
		(folder / name).write_text(name, encoding="utf-8")
	desktop.startApp(["caja", "--no-desktop", str(folder)], title="docs", timeout=60)

	def comeBack(what):
		activate("Fixture window")
		time.sleep(2)
		mark = person.mark()
		activate("docs")
		return person.after(mark, what, "banana dot txt", wait=2)

	activate("docs")
	time.sleep(2)
	person.do("Home", first="apple dot txt 1 of 3")
	person.do("Right", first="banana dot txt 2 of 3")
	said = comeBack("Back in the files")
	person.check(" of 3" not in said, f"the position is said: {said}")
	person.do("Insert+Tab", first="2 of 3")
	person.do("Right", first="cherry dot txt 3 of 3")
	person.do("Left", first="banana dot txt 2 of 3")
	person.run("import sys\nsys.modules['globalPlugins.jawsMigrator.listPosition'].unregister()\nresult = True")
	said = comeBack("Back in the files, without the assistant")
	person.check("2 of 3" in said, f"Linda does not say the position, so nothing is to be mended: {said}")
	person.finish()


@pytest.mark.skipif(not os.environ.get("WNCK"), reason="sona-switch and the library it needs (WNCK) are not here")
def test_theSwitcher(start, desktop):
	"""Sona's own window switcher, which Alt+Tab opens there: each window by its name alone, as JAWS says it. That is Linda's
	own doing, so the assistant has nothing to do there."""
	person = start()
	second = subprocess.Popen(desktop.fixture("gtkFixture"), stdout=subprocess.DEVNULL)
	time.sleep(5)
	libraries = os.pathsep.join(filter(None, (os.environ["WNCK"], os.environ.get("GI_TYPELIB_PATH"))))
	with open(person.folder / "switcher.txt", "w") as log:
		switcher = subprocess.Popen(["python3", str(Path(__file__).with_name("sona-switch")), "show"], env=dict(os.environ, GI_TYPELIB_PATH=libraries), stdout=log, stderr=log)
	try:
		mark = person.mark()
		person.after(mark, "sona-switch", "Fixture window", wait=3, timeout=20)
		said = person.do("Tab", wait=1) + person.do("Down", wait=1)
		print(person.window())
		said += " | ".join(person.speech(mark)).lower()
		person.check(" of " not in said, f"the switcher says positions: {said}")
		person.do("Escape", wait=1.5)
	finally:
		second.kill()
		second.wait(10)
		switcher.terminate()
		switcher.wait(10)
		print((person.folder / "switcher.txt").read_text(errors="replace")[-3000:])
	person.finish()


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Made-up page</title></head><body>
<header><a href="#main">Skip to content</a></header>
<nav aria-label="Main menu"><a href="other.html" title="A second page">Other page</a></nav>
<main id="main"><h1><a href="other.html">News</a></h1><h2>Second part</h2>
<p>First sentence. Second sentence here. Third one.</p>
<ul><li>Bread</li><li>Milk</li></ul>
<div role="group" aria-label="New comment"><button>Send</button></div>
<label>Name <input id="name" value="Bo"></label>
<label>Street <input id="street" placeholder="Where you live"></label>
<input id="reply" placeholder="Join the conversation">
<label><input type="radio" name="r"> First choice</label><label><input type="radio" name="r"> Second choice</label>
<div role="tablist" aria-label="Views"><button role="tab" aria-selected="true">List view</button><button role="tab">Map view</button></div>
<label><input type="checkbox"> Agree</label>
<button onclick="document.getElementById('a').innerHTML='<div role=alert></div>'">Empty alert</button>
<button onclick="document.getElementById('a').innerHTML='<div role=alert>Saved</div>'">Full alert</button><div id="a"></div>
</main></body></html>"""
OTHER = "<!doctype html><html lang=en><title>Second page</title><h1>The second page</h1><p>Some text of it.</p></html>"


def tabs(person):
	"""Tab from the top of the page to its last button."""
	said = []
	while len(said) < 14 and not (said and "full alert" in said[-1]):
		said.append(person.do("Tab", wait=0.8))
	return said


def web(person, desktop, browser):
	"""The web page's features, the same for each browser."""
	(person.folder / "page.html").write_text(PAGE, encoding="utf-8")
	(person.folder / "other.html").write_text(OTHER, encoding="utf-8")
	mark = person.mark()
	browser(desktop, str(person.folder / "page.html"))
	person.after(mark, "The browser", "Made-up page", wait=3, timeout=60)
	person.do("control+Home", first="Skip to content")
	print("- reading down")
	lines = [person.do("Down", wait=0.6) for _ in range(24)]
	person.check(any("main region" in line for line in lines), f"a region has not JAWS's words: {lines}")
	person.check(any("list of 2 items" in line for line in lines), f"a list has not JAWS's words: {lines}")
	person.check(any("group start" in line for line in lines), f"a group has not JAWS's words: {lines}")
	person.do("control+Home")
	print("- the quick navigation keys")
	person.do("d", first="navigation region")
	person.do("d", first=("main region", "heading level 1"))
	person.do("h", first="heading level 2")
	person.do("shift+h", first="heading level 1")
	person.do("l", first="list of 2 items")
	person.do("i")
	person.do("b", first="Send")
	person.do("e", first="Name")
	person.do("e", first="Street")
	person.do("e")
	person.do("r", first="First choice")
	person.do("x", first="Agree")
	print("- sentences")
	person.do("control+Home")
	person.do("2")
	person.do("Down")
	person.do("alt+Down", first="Second sentence here.")
	person.do("alt+Down", first="Third one.")
	person.do("alt+Up", first="Second sentence here.")
	print("- Tab")
	person.do("control+Home")
	tabbed = tabs(person)
	person.check(any("skip to content" in line or "other page" in line for line in tabbed[:2]), tabbed)
	person.check(any("placeholder" in line and "where you live" in line for line in tabbed), f"the hint of an empty field is not said as JAWS says it: {tabbed}")
	print("Browse mode after the tabs:", person.run("import api\nt = api.getFocusObject().treeInterceptor\nresult = [t.passThrough if t else None, api.getFocusObject().name]"))
	print("- the edges of a field")
	person.do("Escape")
	person.do("control+Home")
	person.do("e", first="Name")
	person.do("Return", wait=1.5)
	for key in ("Home", "Left", "Left", "End", "Right", "Right"):
		person.do(key, wait=0.7)
	focus = person.run("import api\nt = api.getFocusObject().treeInterceptor\nresult = [api.getFocusObject().name, t.passThrough]")
	person.check(focus == ["Name", True], f"Left and Right leave the field: {focus}")
	person.do("Escape")
	print("- alerts")
	person.do("control+End")
	person.do("shift+b", first="Empty alert")
	said = person.do("Return", wait=2)
	person.check("alert" not in said.replace("empty alert", ""), f"an empty alert is said: {said}")
	person.do("b", first="Full alert")
	person.do("Return", first="Saved", wait=2)
	print("- the lists")
	for key, words in (("Insert+F7", "Links"), ("Insert+F6", "Heading"), ("Insert+F5", "Form Field")):
		person.do(key, wait=3, first=words)
		person.do("Up")
		person.tour()
		person.do("Escape", wait=1.5)
	print("- another page, back and forward")
	person.do("control+Home")
	person.do("h", first="News")
	person.do("Return", first="Second page", wait=3)
	person.do("Down")
	person.do("alt+Left", first=("Back", "Made-up page"), wait=3)
	person.do("alt+Right", first=("Forward", "Second page"), wait=3)
	person.layer("v")


def suggestions(person, desktop, browser):
	"""The project's stand-in for the address field of visible.com."""
	page = person.folder / "address.html"
	page.write_bytes((PROJECT / "address.html").read_bytes())
	mark = person.mark()
	browser(desktop, str(page))
	person.after(mark, "The browser", "Shop Home Internet", wait=3, timeout=60)
	person.do("control+Home")
	person.do("e", first="Enter your home address")
	person.do("Return", wait=1.5)
	mark = person.mark()
	person.type("241 w pine st")
	person.after(mark, "typed 241 w pine st", wait=2)
	person.do("Down", first=("LISBON", "1 of"), wait=1.5)
	person.do("Down", first=("PAXTON", "2 of"), wait=1.5)
	person.do("Up", first="LISBON", wait=1.5)
	person.do("Return", first="LISBON", wait=2)
	person.do("Insert+Up", first="LISBON")
	person.do("control+z", first="undone", wait=2)
	person.check("lisbon" not in person.do("Insert+Up", first="241 w pine st"), "the field still holds the address")


def firefox(desktop, page):
	from webSession import startFirefox

	startFirefox(desktop, page)


def chromium(desktop, page):
	from chromiumSession import startChromium

	startChromium(desktop, page)


@pytest.mark.parametrize("browser", [firefox, chromium], ids=["firefox", "chromium"])
def test_theWeb(start, desktop, browser):
	# JAWS's keys for its lists of headings and form fields, as the migration writes them.
	person = start(files={**state(), "gestures.ini": "[browseMode.BrowseModeTreeInterceptor]\n\telementsList = kb:NVDA+f6, kb:NVDA+f5\n"})
	web(person, desktop, browser)
	person.finish()


@pytest.mark.parametrize("browser", [firefox, chromium], ids=["firefox", "chromium"])
def test_LindaAlone(start, desktop, browser):
	"""The same pages in Linda without the assistant: what is Linda's own, to compare."""
	person = start(addons=())
	(person.folder / "page.html").write_text(PAGE, encoding="utf-8")
	mark = person.mark()
	browser(desktop, str(person.folder / "page.html"))
	person.after(mark, "The browser", "Made-up page", wait=3, timeout=60)
	person.do("control+Home")
	for key in ("d", "d", "h", "l", "i", "b", "e", "e", "e", "r", "x"):
		person.do(key)
	person.do("control+Home")
	tabs(person)
	person.do("shift+Tab")
	person.do("Return", wait=2)
	person.do("Tab")
	person.do("Return", wait=2)
	person.do("control+Home")
	person.do("Insert+F7", wait=3)
	person.do("Escape")
	person.finish()


@pytest.mark.parametrize("browser", [firefox, chromium], ids=["firefox", "chromium"])
def test_theSuggestions(start, desktop, browser):
	person = start()
	suggestions(person, desktop, browser)
	person.finish()


def test_innerControls(start, desktop):
	"""A check box that only stands for the real one inside it, on the project's stand-in for pizzahut.com."""
	person = start()
	page = person.folder / "pizza.html"
	page.write_bytes((PROJECT / "pizzahut.html").read_bytes())
	mark = person.mark()
	chromium(desktop, str(page))
	person.after(mark, "The browser", "Pizza Hut builder", wait=3, timeout=60)
	person.do("control+Home")
	person.do("x", first="Garlic")
	person.do("space", first="checked", wait=2)
	person.do("x", first="Pepperoni")
	person.do("space", first="checked", wait=3)
	person.do("Up")
	person.do("Down", first="check box checked Pepperoni")
	person.do("space", first="not checked", wait=3)
	person.finish()
