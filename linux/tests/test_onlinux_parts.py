# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.
"""The smaller parts of onlinux, and the words the add-on gets for Linda. Nothing but Python is needed:

	python -m unittest discover -s linux/tests -p "test_onlinux*.py"
"""

import importlib
import os
import struct
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
PROGRAM = ROOT / "addon" / "globalPlugins" / "jawsMigrator"

# The add-on's package without its plugin, which needs a running screen reader, and with onlinux in its place.
package = types.ModuleType("jawsMigrator")
package.__path__ = [str(PROGRAM), str(ROOT / "linux")]
sys.modules.setdefault("jawsMigrator", package)
sys.path[:0] = [str(ROOT / "linux"), str(ROOT / "linux" / "tests"), str(ROOT / "tests")]

import nvdaStubs  # noqa: E402  (the project's imitation of what NVDA has)
import words  # noqa: E402

nvdaStubs.install()

desktop, eloquence, keys, leftOff, notifications = (importlib.import_module(f"jawsMigrator.onlinux.{name}") for name in ("desktop", "eloquence", "keys", "leftOff", "notifications"))

EVV = {f"{language}:{person}": (f"{name} - {who}", code) for language, name, code in ((65536, "US English", "en_US"), (65537, "UK English", "en_GB"), (262144, "German", "de_DE")) for person, who in enumerate(("Reed", "Shelley", "Bobby", "Rocko", "Glen", "Sandy", "Grandma", "Grandpa"), 1)}


def notify(program, replaces, title, text) -> bytes:
	body = b""
	for value in (program, replaces, "icon", title, text):
		body += b"\0" * (-len(body) % 4)
		if isinstance(value, int):
			body += struct.pack("<I", value)
		else:
			data = value.encode("utf-8")
			body += struct.pack("<I", len(data)) + data + b"\0"
	return body


class SlowDrives(unittest.TestCase):
	"""Linda says nothing while the assistant waits for the drives, so it waits only for a moment."""

	def setUp(self):
		try:
			importlib.import_module("wx")
		except ImportError:
			# The package is built without it, and what is tried here asks it for nothing but CallAfter.
			absent = mock.patch.dict(sys.modules, {"wx": mock.MagicMock()})
			absent.start()
			self.addCleanup(absent.stop)
		self.page = importlib.import_module("jawsMigrator.onlinux.sourcePage")
		self.answer, self.late = threading.Event(), []
		for what in (
			mock.patch.object(self.page.windowsFiles, "copyAsPlace", lambda folder: None),
			mock.patch.object(self.page.windowsFiles, "drives", self.drives),
			mock.patch.object(self.page.nvdaEnv, "addonDataDir", lambda: "", create=True),
			mock.patch.object(self.page.wx, "CallAfter", lambda what, *given: what(*given), create=True),
		):
			what.start()
			self.addCleanup(what.stop)
		self.addCleanup(self.answer.set)

	def drives(self):
		self.answer.wait(20)
		return [("/media/windows", ["JAWS 2026"]), ("/media/empty", [])]

	def test_a_drive_that_answers_at_once(self):
		self.answer.set()
		found = self.page.look(self.late.append)
		self.assertEqual((found.places, found.without, found.slow), (["JAWS 2026"], ["/media/empty"], False))
		self.assertEqual(self.late, [])

	def test_a_drive_that_sleeps(self):
		began = time.monotonic()
		found = self.page.look(self.late.append)
		self.assertLess(time.monotonic() - began, 1.5)
		self.assertEqual((found.places, found.without, found.slow), ([], [], True))
		self.answer.set()
		for _ in range(100):
			if self.late:
				break
			time.sleep(0.05)
		self.assertEqual([(late.places, late.without, late.slow) for late in self.late], [(["JAWS 2026"], ["/media/empty"], False)])


class Notifications(unittest.TestCase):
	def test_what_a_program_sends(self):
		self.assertEqual(notifications.parseNotify(notify("Files", 7, "Copied", "Größe 3 MB"), "<"), ("Files", 7, "Copied", "Größe 3 MB"))

	def test_the_marks_in_a_text_are_left_out(self):
		self.assertEqual(notifications.plain("<b>Backup</b> done &amp; safe<br/>12 files, 3 < 4"), "Backup done & safe 12 files, 3 < 4")

	def test_the_address_of_the_bus(self):
		self.assertEqual(notifications._addresses("unix:path=/run/user/1000/bus,guid=0123;tcp:host=x"), ["/run/user/1000/bus"])
		self.assertEqual(notifications._addresses("unix:abstract=/tmp/dbus-1%2c2"), ["\0/tmp/dbus-1,2"])

	def test_a_call_is_whole(self):
		call = notifications._call(3, "org.freedesktop.DBus", "Hello")
		length, serial, fields = struct.unpack("<III", call[4:16])
		self.assertEqual((length, serial), (0, 3))
		self.assertEqual(len(call), 16 + fields + (-(16 + fields) % 8))
		self.assertEqual(notifications._headers(call[16 : 16 + fields], "<")[3], "Hello")


class Voices(unittest.TestCase):
	def test_the_person_in_the_language_asked_for(self):
		for person, language, voice in (("Shelly", "en_US", "65536:2"), ("Shelley", "en_GB", "65537:2"), ("Glen", "de_DE", "262144:5"), ("Rocko", "fr_FR", "65536:4"), ("Nobody", "en_US", None)):
			self.assertEqual(eloquence.personVoice(EVV, person, language), voice, (person, language))

	def test_only_for_openevv(self):
		self.assertIsNone(eloquence.personVoice({"en-us": ("English", "en_US")}, "Reed", "en_US"))
		self.assertFalse(eloquence.isOpenEvv({}))


class Keys(unittest.TestCase):
	"""onlinux/keys.py: the keys Linda holds back."""

	class Field:
		def script_own(self, gesture):
			return "own"

		def getScript(self, gesture):
			return {"down": self.script_own, "enter": getattr(self, "script_heldBack", None)}.get(gesture)

	def test_a_key_that_is_only_held_back_has_no_script(self):
		Field = type("Field", (self.Field,), {})
		keys.keepFromPage(Field, ("downArrow", "enter", "control+z"))
		self.assertTrue(Field.keepsGesturesFromApplication)
		self.assertEqual(Field._Field__gestures, {"kb:downArrow": "heldBack", "kb:enter": "heldBack", "kb:control+z": "heldBack"})
		field = Field()
		self.assertEqual(field.getScript("down")(None), "own")
		self.assertIsNone(field.getScript("enter"))
		self.assertIsNone(field.getScript("x"))

	def test_every_key_of_the_layer(self):
		found = keys.everyKey("layerUnknown")
		self.assertEqual(set(found.values()), {"layerUnknown"})
		for key in ("kb:q", "kb:shift+q", "kb:control+q", "kb:space", "kb:f12", "kb:escape"):
			self.assertIn(key, found)


class LeftOff(unittest.TestCase):
	def test_every_part_has_a_reason_and_a_file(self):
		for name, (what, kind, reason) in leftOff.LEFT_OFF.items():
			self.assertTrue((PROGRAM / f"{name}.py").is_file(), name)
			self.assertIn(kind, (leftOff.WINDOWS, leftOff.NOT_NEEDED))
			self.assertTrue(what and reason.endswith("."), name)
			part = leftOff.standIn("jawsMigrator", name)
			self.assertIs(part.isRegistered(), False)
			for each in (part.wanted, part.register, part.unregister):
				self.assertTrue(callable(each))

	def test_what_the_others_ask_of_a_part_is_there(self):
		"""The stand-ins have every name that the plugin and the shared modules use of the parts that are left off."""
		import ast

		for file in [*PROGRAM.glob("*.py"), *PROGRAM.glob("gui/*.py")]:
			if file.stem in leftOff.LEFT_OFF:
				continue
			tree = ast.parse(file.read_text(encoding="utf-8"))
			for node in ast.walk(tree):
				if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in leftOff.LEFT_OFF:
					self.assertTrue(hasattr(leftOff.standIn("jawsMigrator", node.value.id), node.attr), f"{file.name}, line {node.lineno}: {node.value.id}.{node.attr}")

	def test_the_check_boxes_and_commands_exist(self):
		panel, plugin = (PROGRAM / "gui" / "settingsPanel.py").read_text(encoding="utf-8"), (PROGRAM / "__init__.py").read_text(encoding="utf-8")
		for name in leftOff.CHECK_BOXES:
			self.assertIn(f"self.{name} = ", panel)
		for name in leftOff.SCRIPTS:
			self.assertIn(f"def script_{name}(", plugin)


class Desktop(unittest.TestCase):
	def test_the_names_of_the_programs(self):
		with tempfile.TemporaryDirectory() as folder:
			for name, text in {
				"writer.desktop": "[Desktop Entry]\nType=Application\nName=LibreOffice Writer\nExec=libreoffice --writer %U\n",
				"start.desktop": "[Desktop Entry]\nType=Application\nName=LibreOffice\nName[de]=LibreOffice auf Deutsch\nExec=libreoffice %U\n",
				"env.desktop": '[Desktop Entry]\nName=Notes\nExec=env GDK=1 "/opt/notes/notes-app" --new\n[Desktop Action x]\nName=Other\nExec=other\n',
				"broken.desktop": "no entry at all\n",
			}.items():
				Path(folder, name).write_text(text, encoding="utf-8")
			self.assertEqual({command: title for command, (title, _words) in desktop.readTitles([folder, os.path.join(folder, "none")]).items()}, {"libreoffice": "LibreOffice", "notes-app": "Notes"})

	def test_the_tray_of_mate(self):
		for name, role, tray in (
			("mate-panel", "button", True), (".mate-indicator-applet-complete-wrapped", "menuItem", True),
			("mate-panel", "toggleButton", False), ("pluma", "button", False),
		):
			with self.subTest(name, role=role), mock.patch.dict(sys.modules, controlTypes=types.SimpleNamespace(Role=types.SimpleNamespace(TOGGLEBUTTON="toggleButton"))):
				self.assertIs(desktop.isTrayIcon(types.SimpleNamespace(role=role, appModule=types.SimpleNamespace(appName=name))), tray)

	def test_a_programs_version(self):
		appVersion, system = importlib.import_module("jawsMigrator.appVersion"), importlib.import_module("jawsMigrator.system")
		titles = {"firefox": ("Firefox Web Browser", 1), "libreoffice": ("LibreOffice", 1)}
		with mock.patch.object(system, "LINUX", True), mock.patch.object(desktop, "_titles", titles), mock.patch.object(desktop, "isLinda", return_value=False):
			for name, product, version, said in (
				("firefox", "firefox", "140.0", "Firefox Web Browser Version 140.0"),
				# A program that no package tells about: its own name, and no version made up.
				("outlook", "", "", "outlook Version unknown"),
				("soffice.bin", "libreoffice", "25.2", "LibreOffice Version 25.2"),
			):
				module = types.SimpleNamespace(appName=name, productName=product, productVersion=version, processID=1)
				self.assertEqual(appVersion.programVersion(module), said)

	def test_the_same_programs_here(self):
		self.assertEqual(desktop.namesHere(["chrome", "winword", "soffice"]), ["chrome", "chromium", "winword", "soffice", "soffice.bin"])


class Names(unittest.TestCase):
	def test_whatever_the_capitals(self):
		system = importlib.import_module("jawsMigrator.system")
		with tempfile.TemporaryDirectory() as folder, mock.patch.object(system, "LINUX", True):
			Path(folder, "SOUNDS").mkdir()
			Path(folder, "SOUNDS", "KeyLayerSound.wav").write_bytes(b"RIFF")
			self.assertTrue(os.path.samefile(system.anyCase(folder, "Sounds", "keylayersound.WAV"), os.path.join(folder, "SOUNDS", "KeyLayerSound.wav")))
			self.assertEqual(system.anyCase(folder, "Sounds", "no.wav"), os.path.join(folder, "SOUNDS", "no.wav"))
			self.assertEqual(system.anyCase(os.path.join(folder, "none"), "a"), os.path.join(folder, "none", "a"))


class Originals(unittest.TestCase):
	def test_jaws_is_never_written(self):
		"""The assistant writes neither where the settings were copied from nor into the zip file they came in."""
		import madeUpJaws

		safety, source, system, windowsFiles, nvdaEnv = (importlib.import_module(f"jawsMigrator.{name}") for name in ("safety", "onlinux.source", "system", "onlinux.windowsFiles", "nvdaEnv"))
		with tempfile.TemporaryDirectory() as folder:
			drive, copied, data = os.path.join(folder, "drive"), os.path.join(folder, "copied"), os.path.join(folder, "data")
			madeUpJaws.write("drive", drive)
			madeUpJaws.write("copy", copied)
			archive = os.path.join(folder, "jaws.zip")
			madeUpJaws.writeZip(archive)
			for places, inside in ((windowsFiles.placesInFolder(drive), drive), (windowsFiles.placesInFolder(copied), copied), (windowsFiles.placesInZip(archive), archive)):
				self.assertTrue(places, inside)
				windowsFiles.copy(places[0], data)
				with mock.patch.object(system, "LINUX", True), mock.patch.object(nvdaEnv, "addonDataDir", return_value=data), mock.patch.object(safety, "_roots", None):
					roots = source.originals()
					self.assertTrue(roots)
					for root in roots:
						self.assertTrue(os.path.normpath(root).startswith(os.path.normpath(inside)), root)
						for path in (root, os.path.join(root, "Settings", "enu", "x.jcf")):
							with self.assertRaises(safety.JawsProtectedError):
								safety.checkWritable(path)
					ours = os.path.join(data, "report.txt")
					self.assertEqual(safety.checkWritable(ours), ours)


class Words(unittest.TestCase):
	def test_the_name(self):
		for before, after in (
			("NVDA's settings", "Linda's settings"), ("Open an NVDA menu", "Open a Linda menu"), ("&NVDA", "&Linda"), ("done.\\nNVDA stays", "done.\\nLinda stays"),
			("only for NVDA on Windows", "only for NVDA on Windows"), ("NVDAObjects", "NVDAObjects"), ("triggerNVDAExit", "triggerNVDAExit"), ("NVDA_KEY", "NVDA_KEY"),
		):
			self.assertEqual(words.forLinda(before), after)

	def test_only_texts_are_touched(self):
		source = '"""About NVDA."""\n# NVDA\nNVDA = "NVDA"\nkey = "kb:NVDA+j"\nsays = f"Restart NVDA{NVDA}, {\'NVDA is\'}"\n'
		self.assertEqual(words.rename(source), source.replace("Restart NVDA", "Restart Linda").replace("'NVDA is'", "'Linda is'"))

	def test_every_phrase_is_still_there(self):
		for name in words.PIECES:
			words.change(name, (PROGRAM / name).read_text(encoding="utf-8"))


if __name__ == "__main__":
	unittest.main()
