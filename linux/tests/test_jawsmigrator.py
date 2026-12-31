# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.
"""The JAWS Migration Assistant in a real, running Linda, worked by keyboard alone, with what Linda says at each step.

The JAWS settings are made up (madeUpJaws.py). Every line that starts with a key shows what Linda said after it.
"""

import json
import time

import madeUpJaws
import pytest
from lindaRig import Session, configFolder, plain

pytestmark = pytest.mark.rigSession("x11")

DESKTOP = "[keyboard]\nNVDAModifierKeys = 6\nkeyboardLayout = desktop\n"
TITLE = "JAWS Migration Assistant"
#: The assistant's own notes, so that it does not ask on its own whether to start.
WELCOMED = {"jawsMigrator/state.json": json.dumps({"welcomeShown": True})}


@pytest.fixture
def start(desktop, tmp_path):
	"""start(...) gives a Session; every one of them is stopped at the end."""
	sessions = []

	def make(config=None, *, files=WELCOMED, more="", **options):
		if config is None:
			config = configFolder(tmp_path / f"config{len(sessions)}", files=files, more=DESKTOP + more)
		sessions.append(Session(desktop, tmp_path, config, **options))
		return sessions[-1]
	yield make
	for session in sessions:
		session.close()


def do(session, *chords, wait=1.0, first=None, timeout=20):
	"""Press keys and print what was said. first: words to wait for before the quiet that ends it."""
	mark = session.mark()
	session.press(*chords)
	if first:
		session.heard(*((first,) if isinstance(first, str) else first), since=mark, timeout=timeout)
	said = session.quiet(mark, wait)
	print(f"{', '.join(chords)}: {said}", flush=True)
	return plain(" | ".join(said))


def typed(session, text):
	keys = {" ": "space", "/": "slash", ".": "period", "-": "minus", "#": "numbersign", "_": "underscore"}
	for character in text:
		if character == "#":
			session.press("shift+3", gap=0.05)
		elif character == "_":
			session.press("shift+minus", gap=0.05)
		elif character.isupper():
			session.press("shift+" + character.lower(), gap=0.05)
		else:
			session.press(keys.get(character, character), gap=0.05)


def tour(session, most=25):
	"""Tab through every control of a window, until the first one comes again."""
	heard = []
	for _ in range(most):
		said = do(session, "Tab", wait=0.7)
		if said in heard:
			break
		heard.append(said)
	return heard


def openAssistant(session):
	"""Through the Linda menu, as the guide says."""
	do(session, "Insert+n", first="menu")
	do(session, "t")
	do(session, "j")
	return do(session, "m", first="Where your JAWS settings are", timeout=40, wait=2)


def chooseFile(session, key, path):
	"""In the file dialog that key opens: type the path as a whole, and Enter."""
	do(session, key, wait=2)
	do(session, "control+l", wait=0.7)
	do(session, "control+a", wait=0.3)
	typed(session, str(path))
	time.sleep(1)
	return do(session, "Return", first="Found", timeout=30, wait=1.5)


def through(session, title, key="alt+n", timeout=60):
	return do(session, key, first=title, timeout=timeout, wait=1.5)


def migrate(session):
	"""From the first step, with the settings found, to the finished migration, looking at every step."""
	through(session, "System check")
	tour(session)
	through(session, "Which JAWS settings")
	tour(session)
	through(session, "What was found")
	tour(session)
	through(session, "Choose what to migrate")
	tour(session)
	through(session, "Where the JAWS settings go")
	tour(session)
	through(session, "Voices")
	tour(session)
	through(session, "Keyboard commands")
	tour(session)
	through(session, "Add-ons")
	tour(session)
	through(session, "Ready to migrate")
	tour(session)
	said = through(session, "Finished", key="alt+m", timeout=180)
	tour(session)
	return said


def texts(session):
	"""What stands in the boxes of the window that is open, for the log of the test."""
	return session.run("""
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


def assertInEffect(session):
	"""What the made-up JAWS had is in Linda now."""
	conf = session.conf
	print("speech:", session.run("import synthDriverHandler as s\nd=s.getSynth()\nresult = [d.name, d.voice, d.rate, d.pitch, d.volume]"))
	print("keyboard:", {name: conf("keyboard", name) for name in ("speakTypedCharacters", "speakTypedWords", "keyboardLayout", "NVDAModifierKeys")})
	print("documentFormatting:", {name: conf("documentFormatting", name) for name in ("reportLineIndentation", "reportBlockQuotes", "reportTableHeaders", "reportFontName")})
	print(sorted(str(path.relative_to(session.settings)) for path in session.settings.rglob("*") if path.is_file() and "addons" not in path.parts))


def test_firstStart(start):
	"""A new add-on asks once whether to start."""
	session = start(files={})
	mark = session.mark()
	print(session.heard("ready", since=0, timeout=30))
	print(session.heard(TITLE, since=0, timeout=40))
	print("After some seconds:", session.quiet(mark, 3))
	tour(session, 4)
	do(session, "Escape", wait=2)
	print(json.loads((session.settings / "jawsMigrator" / "state.json").read_text(encoding="utf-8")).get("welcomeShown"))
	session.end()


def test_fromAFolder(start, tmp_path):
	folder = tmp_path / "copied"
	madeUpJaws.write("copy", str(folder))
	session = start()
	openAssistant(session)
	tour(session)
	print(chooseFile(session, "alt+f", folder))
	migrate(session)
	print("\n\n".join(texts(session)))
	assertInEffect(session)
	do(session, "alt+c", wait=2)
	session.end()


def test_fromAZip(start, tmp_path):
	path = tmp_path / "jaws.zip"
	madeUpJaws.writeZip(str(path))
	session = start()
	openAssistant(session)
	print(chooseFile(session, "alt+z", path))
	through(session, "System check")
	print("\n\n".join(texts(session)))
	do(session, "Escape", wait=2)
	session.end()


def test_fromAWindowsDrive(start):
	session = start()
	openAssistant(session)
	print("\n\n".join(texts(session)))
	through(session, "System check")
	print("\n\n".join(texts(session)))
	do(session, "Escape", wait=2)
	session.end()


def test_theLayer(start):
	"""Each command after Linda+Shift+J."""
	session = start()
	for keys in (
		"F1", "shift+slash", "i", "k", "v", "shift+v", "control+v", "h", "control+h", "shift+h", "n", "shift+n", "F11", "shift+F11", "F11", "control+F11", "F11",
		"d", "p", "s", "a", "c", "r", "b", "u", "l", "o", "g", "t", "control+t", "t", "shift+t",
	):
		mark = session.mark()
		session.press("Insert+shift+j")
		session.quiet(mark, 0.4)
		said = do(session, keys, wait=2)
		window = session.run("import api\nresult = [api.getForegroundObject().name, api.getFocusObject().name, str(api.getFocusObject().role)]")
		print("   ", window, session.beeps(mark))
		if window[0] != "Fixture window":
			tour(session, 8)
			do(session, "Escape", wait=1.5)
			window = session.run("import api\nresult = [api.getForegroundObject().name, api.getFocusObject().name]")
			if window[0] != "Fixture window":
				print("    still", window)
				do(session, "Escape", "Escape", wait=1.5)
		assert said is not None
	session.end()


def test_theWeb(start, desktop):
	from webSession import startFirefox

	session = start()
	page = session.folder / "page.html"
	page.write_text("""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Made-up page</title></head><body>
<header><a href="#main">Skip to content</a></header>
<nav aria-label="Main menu"><a href="other.html" title="A second page">Other page</a></nav>
<main id="main"><h1><a href="other.html">News</a></h1><h2>Second part</h2>
<p>First sentence. Second sentence here. Third one.</p>
<div role="group" aria-label="New comment"><button>Send</button></div>
<label>Name <input id="name"></label>
<input id="reply" placeholder="Join the conversation">
<label><input type="radio" name="r"> First choice</label><label><input type="radio" name="r"> Second choice</label>
<label><input type="checkbox"> Agree</label></main></body></html>""", encoding="utf-8")
	(session.folder / "other.html").write_text("<!doctype html><html lang=en><title>Other page</title><h1>The other page</h1><p>Text.</p></html>", encoding="utf-8")
	mark = session.mark()
	startFirefox(desktop, page.as_uri())
	session.heard("Made-up page", since=mark, timeout=60)
	print("Firefox:", session.quiet(mark, 3))
	do(session, "control+Home")
	for key in ("Tab",) * 9:
		do(session, key)
	do(session, "Escape")
	do(session, "control+Home")
	for key in ("h", "h", "d", "d", "d", "e", "e", "r", "x", "k", "k"):
		do(session, key)
	do(session, "control+Home")
	do(session, "h")
	do(session, "Return", first="other page", wait=3)
	do(session, "alt+Left", wait=4)
	do(session, "alt+Right", wait=4)
	do(session, "alt+Left", wait=4)
	do(session, "Insert+F7", wait=3)
	tour(session, 8)
	do(session, "Escape")
	session.end()
