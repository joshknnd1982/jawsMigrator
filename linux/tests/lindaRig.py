# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.
"""An add-on in a real, running Linda, in the sandbox of Linda's own tests (tests/linux/rig of github.com/sona-linux/linda).

This file and the tests beside it are copied into Linda's folder tests/linux and run there (.github/workflows/nix.yml).
ADDON names the add-on as the package made it. A second, small add-on, the witness, writes down what Linda says, each beep and
each sound as they happen, whichever synthesizer speaks, and runs lines of Python inside Linda, so that a test can read the
settings and set up what a person sets up in a dialog. The keys are real key presses.
"""

import json
import os
import re
import shutil
import tempfile
import textwrap
import time
from pathlib import Path

import desktopSession
import harness
import ownGuiSession
from keydStandIn import StandIn, virtualKeyboardName
from keySession import Keyboard

ADDON = Path(os.environ["ADDON"])

WITNESS = '''
import glob
import json
import os
import threading
import time
import traceback

import globalPluginHandler
import nvwave
import synthDriverHandler
import tones
from speech.commands import (
	BeepCommand, CharacterModeCommand, LangChangeCommand, PitchCommand, RateCommand, VolumeCommand, WaveFileCommand)

FOLDER = os.environ["RIG_WITNESS"]


def onMain(fn, *args):
	"""Something done in Linda's main thread, and what came of it."""
	import wx
	done, kept = threading.Event(), {}

	def work():
		try:
			kept["result"] = fn(*args)
		except BaseException as e:
			kept["error"] = e
		finally:
			done.set()
	wx.CallAfter(work)
	if not done.wait(60):
		raise TimeoutError("Linda's main thread did not do it within a minute")
	if "error" in kept:
		raise kept["error"]
	return kept.get("result")


def part(item):
	if isinstance(item, str):
		return item
	if isinstance(item, (PitchCommand, RateCommand, VolumeCommand)):
		return {item.settingName: item.newValue}
	if isinstance(item, CharacterModeCommand):
		return {"characters": item.state}
	if isinstance(item, LangChangeCommand):
		return {"language": item.lang}
	return {"command": type(item).__name__}


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	def __init__(self):
		super().__init__()
		self.lock = threading.Lock()
		self.file = open(os.path.join(FOLDER, "heard.jsonl"), "a", encoding="utf-8", buffering=1)
		tones.decide_beep.register(self.onBeep)
		nvwave.decide_playWaveFile.register(self.onSound)
		synthDriverHandler.synthChanged.register(self.onSynth)
		if synthDriverHandler.getSynth():
			self.onSynth(synthDriverHandler.getSynth())
		threading.Thread(target=self.work, daemon=True, name="witness").start()

	def record(self, kind, **fields):
		with self.lock:
			self.file.write(json.dumps({"kind": kind, "t": time.monotonic(), **fields}, default=repr) + "\\n")

	def onBeep(self, hz, length, left=50, right=50, isSpeechBeepCommand=False):
		self.record("beep", hz=hz, length=length)
		return True

	def onSound(self, fileName, **_others):
		self.record("sound", file=fileName)
		return True

	def onSynth(self, synth, **_others):
		if hasattr(synth, "_witnessed"):
			return
		synth._witnessed = speak = synth.speak

		def heard(sequence):
			facts = {name: getattr(synth, name) for name in ("voice", "variant", "rate", "pitch", "volume") if synth.isSupported(name)}
			self.record("speech", synth=synth.name, parts=[part(item) for item in sequence], **facts)
			speak(sequence)
		synth.speak = heard
		self.record("synth", synth=synth.name)

	def work(self):
		while True:
			for path in sorted(glob.glob(os.path.join(FOLDER, "*.py"))):
				with open(path, encoding="utf-8") as f:
					code = f.read()
				os.remove(path)
				threading.Thread(target=self.run, args=(path, code), daemon=True).start()
			time.sleep(0.03)

	def run(self, path, code):
		names = {"onMain": onMain, "witness": self}
		try:
			# In the main thread unless the first line says otherwise: that is where Linda's own dialogs work.
			if code.lstrip().startswith("# beside"):
				exec(compile(code, path, "exec"), names)
			else:
				onMain(exec, compile(code, path, "exec"), names)
			answer = {"result": names.get("result")}
		except BaseException:
			answer = {"error": traceback.format_exc()}
		with open(path + ".part", "w", encoding="utf-8") as f:
			json.dump(answer, f, default=repr)
		os.replace(path + ".part", path[:-3] + ".json")
'''
MANIFEST = '''name = rigWitness
summary = "Writes down what is heard, for tests"
description = """For the tests of an add-on"""
author = "Josh Kennedy"
version = 1.0.0
minimumNVDAVersion = 2024.1
lastTestedNVDAVersion = 2026.3
platforms = linux
'''


def plain(text):
	"""Speech as it is compared: small letters, single spaces."""
	return " ".join(str(text).lower().split())


def configFolder(directory, *, addons=(ADDON,), replace=None, more="", files=None):
	"""A settings folder of Linda's with the add-on and the witness in it. more: lines to add to nvda.ini."""
	path = ownGuiSession.sessionConfig(directory, replace=replace)
	if more:
		# Sections that are there already may not come twice, so what is added goes by configobj's own rules: read and merged.
		from configobj import ConfigObj

		settings = ConfigObj(str(path), encoding="utf-8")
		settings.merge(ConfigObj(textwrap.dedent(more).splitlines(), encoding="utf-8"))
		settings.write()
	for addon in addons:
		shutil.copytree(addon, directory / "addons" / addon.name, copy_function=shutil.copyfile)
	for folder, _folders, _names in os.walk(directory / "addons"):
		os.chmod(folder, 0o755)
	witness = directory / "addons" / "rigWitness"
	(witness / "globalPlugins").mkdir(parents=True)
	(witness / "manifest.ini").write_text(MANIFEST, encoding="utf-8")
	(witness / "globalPlugins" / "rigWitness.py").write_text(WITNESS, encoding="utf-8")
	for name, content in (files or {}).items():
		target = directory / name
		target.parent.mkdir(parents=True, exist_ok=True)
		target.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
	return directory


class Session:
	"""One Linda with the add-on in it, beside the GTK window of Linda's own tests, whose button Press me has the focus.

	config: a settings folder, which is copied, or the Session it goes on from, whose settings are taken as they are now.
	route: "x11", keys from the display, as on Sona's MATE desktop, or "kernel", keys through linda-keyd, as on its KDE desktop.
	"""

	def __init__(self, desktop, directory, config, *, route="x11", app=True, env=None, first="Press me"):
		self.desktop, self.route, self.count = desktop, route, 0
		self.folder = Path(tempfile.mkdtemp(prefix="witness-", dir=directory))
		self.sounds = self.folder / "sounds"
		self.sounds.mkdir()
		self.keyboard = self.standIn = None
		env = {"RIG_WITNESS": str(self.folder), "LINDA_AUDIO_CAPTURE_DIR": str(self.sounds), **(env or {})}
		if route == "kernel":
			self.socketFolder = Path(tempfile.mkdtemp(prefix="keyd", dir="/tmp"))
			self.standIn = StandIn(self.socketFolder / "socket")
			self.standIn.__enter__()
			desktop.standIn = self.standIn
			env |= {"LINDA_TEST_KEYD_SOCKET": self.standIn.path, "LINDA_TEST_KEYD_VIRTUAL": virtualKeyboardName()}
		else:
			self.keyboard = Keyboard()
		if app:
			window = desktop.startApp(desktop.fixture("gtkFixture"), title="Fixture window")
			assert window.stdout.readline() == "ready\n"
		desktopSession.activate("Fixture window")
		self.nvda = desktop.startNVDA(config.settings if isinstance(config, Session) else config, env=env)
		if first:
			self.heard(first, since=0, timeout=90)
		if self.standIn:
			self.standIn.waitFor(lambda: self.standIn.capturing, 20)
			self.nvda.waitForLog("Keys come from the kernel through linda-keyd: linda-keyd admitted NVDA", 10)
		time.sleep(1)

	@property
	def settings(self):
		"""Linda's settings folder of this run."""
		return self.nvda.directory / "config"

	@property
	def log(self):
		return self.nvda.text("nvda.log")

	# What a person does

	def press(self, *chords, gap=0.15):
		for chord in chords:
			if self.standIn:
				self.desktop.press(chord, gap=gap)
			else:
				self.keyboard.press(chord, hold=0.05)
				time.sleep(gap)

	# What came of it

	def records(self, since=0):
		path = self.folder / "heard.jsonl"
		if not path.exists():
			return []
		lines = path.read_text(encoding="utf-8").split("\n")
		return [json.loads(line) for line in lines[since:-1]]

	def mark(self):
		return len(self.records())

	def speech(self, since=0):
		"""What was said after the mark, a line for each time the synthesizer was given something to say."""
		said = (" ".join(" ".join(item for item in one["parts"] if isinstance(item, str)).split()) for one in self.records(since) if one["kind"] == "speech")
		return [line for line in said if line]

	def beeps(self, since=0):
		return [(one["hz"], one["length"]) for one in self.records(since) if one["kind"] == "beep"]

	def soundFiles(self, since=0):
		return [one["file"] for one in self.records(since) if one["kind"] == "sound"]

	def wait(self, true, since, what, timeout=10):
		deadline = time.monotonic() + timeout
		while not true():
			assert self.nvda.process.poll() is None, self.nvda.describe()
			assert time.monotonic() < deadline, f"not within {timeout} s: {what}\nheard: {self.records(since)}\nlog: {self.log[-5000:]}"
			time.sleep(0.05)

	def heard(self, *parts, since, timeout=10):
		"""Wait until each of the parts was said after the mark, in this order. Everything that was said, as one text."""
		def text():
			return plain(" | ".join(self.speech(since)))

		def true():
			at = 0
			for part in parts:
				at = text().find(plain(part), at) + 1
				if not at:
					return False
			return True
		self.wait(true, since, parts, timeout)
		return text()

	def quiet(self, since, seconds=0.8):
		"""Everything said after the mark, once nothing more was said for a while."""
		count, still = -1, time.monotonic()
		while time.monotonic() - still < seconds:
			if (now := len(self.records(since))) != count:
				count, still = now, time.monotonic()
			time.sleep(0.05)
		return self.speech(since)

	# Lines of Python inside Linda

	def begin(self, code):
		self.count += 1
		path = self.folder / f"{self.count:04d}.py"
		new = path.with_suffix(".new")
		new.write_text(textwrap.dedent(code), encoding="utf-8")
		new.rename(path)
		return self.count

	def result(self, number, timeout=60):
		path = self.folder / f"{number:04d}.json"
		deadline = time.monotonic() + timeout
		while not path.exists():
			assert self.nvda.process.poll() is None, self.nvda.describe()
			assert time.monotonic() < deadline, f"nothing came back within {timeout} s\n{self.nvda.describe()}"
			time.sleep(0.03)
		answer = json.loads(path.read_text(encoding="utf-8"))
		assert "error" not in answer, answer["error"]
		return answer.get("result")

	def run(self, code, timeout=60):
		return self.result(self.begin(code), timeout)

	def conf(self, *path):
		return self.run(f"import config\nresult = config.conf\nfor part in {path!r}:\n\tresult = result[part]")

	# The end

	def end(self, *, kill=False, allowed=()):
		"""Linda ends by itself, with nothing in its log that is an error. allowed: patterns of errors the test expects."""
		process = self.nvda.process
		if kill:
			process.kill()
			process.wait()
			return
		process.terminate()
		assert self.nvda.waitForExit(30) == 0, self.nvda.describe()
		if not allowed:
			self.nvda.assertClean(logNames=("nvda.log",))
			return
		self.nvda.assertClean(ignoring=("logErrors",))
		log = self.log

		def whole(record):
			"""The record with what stands under its first line."""
			start = log.find(str(record))
			return re.split(r"\n(?=[A-Z]+ - \S+ \()", log[start:], maxsplit=1)[0] if start >= 0 else str(record)
		errors = [whole(record) for record in harness.nvdaLogErrorRecords(log)]
		strange = [text for text in errors if not any(re.search(pattern, text) for pattern in allowed)]
		assert not strange, "\n".join(map(str, strange))

	def close(self):
		"""Stop what this session started beside the desktop's own programs."""
		if self.nvda.process.poll() is None:
			self.nvda.process.terminate()
			try:
				self.nvda.process.wait(20)
			except Exception:  # noqa: BLE001
				self.nvda.process.kill()
				self.nvda.process.wait()
		if self.keyboard:
			self.keyboard.close()
			self.keyboard = None
		if self.standIn:
			self.standIn.__exit__(None, None, None)
			shutil.rmtree(self.socketFolder, ignore_errors=True)
			self.desktop.standIn = self.standIn = None
