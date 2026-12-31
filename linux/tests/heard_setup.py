# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.
"""The setup window of the installed package beside a running screen reader, worked with real key presses.

	desktop.sh python3 heard_setup.py linda|orca PACKAGE READER...

It is started as the entry in the applications menu starts it. Every line shows the key and what the screen reader said.
Nothing here is ever heard: Linda writes what it says in its log, and Orca speaks through a Speech Dispatcher whose only
voice writes it down.
"""

import ast
import atexit
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LINDA_CONFIG = """schemaVersion = 25
[general]
	language = en
	playStartAndExitSounds = False
	showWelcomeDialogAtStartup = False
[speech]
	synth = silence
[braille]
	display = noBraille
[keyboard]
	NVDAModifierKeys = 6
[addonStore]
	automaticUpdates = disabled
	baseServerURL = http://127.0.0.1:1
"""


def wait(what, seconds=10):
	"""The first true answer of what(), or its last one when the time is over."""
	until = time.monotonic() + seconds
	while not (answer := what()) and time.monotonic() < until:
		time.sleep(0.1)
	return answer


def start(command, env, out):
	process = subprocess.Popen(command, env=env, stdout=open(out, "w"), stderr=subprocess.STDOUT, start_new_session=True)

	def stop():
		for how in (signal.SIGTERM, signal.SIGKILL):
			if process.poll() is None:
				os.killpg(process.pid, how)
				try:
					process.wait(8)
				except subprocess.TimeoutExpired:
					pass
	atexit.register(stop)
	return process


def text(path):
	return path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""


def run(*command):
	return subprocess.run(command, capture_output=True, text=True, timeout=30, check=False).stdout.strip()


class Reader:
	def __init__(self, which, command, folder):
		self.which, self.folder, self.seen = which, folder, 0
		self.log, self.record = folder / "reader.log", folder / "said.jsonl"
		home, runtime = folder / "reader-home", folder / "run"
		home.mkdir()
		runtime.mkdir(mode=0o700)
		env = dict(os.environ, HOME=str(home), XDG_RUNTIME_DIR=str(runtime))
		if which == "linda":
			config = folder / "linda"
			config.mkdir()
			(config / "nvda.ini").write_text(LINDA_CONFIG)
			command = [*command, "-c", str(config), "-f", str(self.log), "-l", "12", "--disable-addons"]
		else:
			self.dispatcher(runtime)
			command = [*command, "--debug-file", str(self.log)]
		self.process = start(command, env, folder / "reader.txt")
		begun = (lambda: "initialized" in text(self.log)) if which == "linda" else (lambda: len(text(self.log)) > 2000)
		assert wait(begun, 90) and self.process.poll() is None, text(folder / "reader.txt")[-3000:]
		time.sleep(3)

	def dispatcher(self, runtime):
		config = self.folder / "sdconf"
		(config / "modules").mkdir(parents=True)
		(runtime / "speech-dispatcher").mkdir()
		self.record.touch()
		(config / "modules" / "writer.conf").write_text(f"name writer\nlog {self.record}\nms_per_char 5\nvoice male1 en-US none\n")
		(config / "speechd.conf").write_text(
			'LogLevel 3\nAudioOutputMethod "pulse"\nDefaultLanguage "en"\nDefaultRate 50\n'
			f'AddModule "writer" "{HERE}/sd_record.py" "writer.conf"\nDefaultModule writer\n')
		socket = runtime / "speech-dispatcher" / "speechd.sock"
		start(
			["speech-dispatcher", "-s", "-t", "0", "-C", str(config), "-L", str(self.folder), "-P", str(self.folder / "sd.pid"),
			"-c", "unix_socket", "-S", str(socket)], dict(os.environ), self.folder / "dispatcher.txt")
		assert wait(socket.exists, 20), "speech-dispatcher did not start"

	def all(self):
		if self.which == "orca":
			said = [json.loads(line) for line in text(self.record).splitlines() if line.endswith("}")]
			return [" ".join(one["text"].split()) for one in said if one["event"] == "say"]
		out = []
		for found in re.findall(r"^Speaking (\[.*\])$", text(self.log), re.M):
			words = re.findall(r"""'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*\"""", re.sub(r"\w+Command \([^)]*\)", "", found))
			out.append(" ".join(" ".join(ast.literal_eval(word) for word in words).split()))
		return [one for one in out if one]

	def after(self, act, *words, seconds=12):
		"""What it says because of this: everything until it has said the words, and a little longer."""
		self.seen = len(self.all())
		act()

		def heard():
			said = plain(" ".join(self.all()[self.seen:]))
			return all(plain(word) in said for word in words)
		done = wait(heard, seconds)
		time.sleep(1.2)
		said = self.all()[self.seen:]
		print(f"        said: {said}", flush=True)
		assert done, f"not said: {[word for word in words if plain(word) not in plain(' '.join(said))]}"
		return said


def plain(words):
	return re.sub(r"[^a-z0-9]+", " ", words.lower()).strip()


def key(*names):
	print("    keys:", *names, flush=True)
	subprocess.run(["xdotool", "key", "--delay", "40", *names], check=True, timeout=30)


def main():
	which, package, command = sys.argv[1], Path(sys.argv[2]).resolve(), sys.argv[3:]
	facts = json.loads(next((package / "share" / "linda" / "setup").glob("*.json")).read_text(encoding="utf-8"))
	name, title = facts["title"], f"Add {facts['title']} to Linda"
	entry = text(next((package / "share" / "applications").glob("*.desktop")))
	assert f"Name={title}\n" in entry
	words = re.search(r"^Exec=(.*)$", entry, re.M)[1].split()
	run("gsettings", "set", "org.gnome.desktop.interface", "toolkit-accessibility", "true")
	folder = Path(tempfile.mkdtemp(prefix="heard-"))
	reader = Reader(which, command, folder)
	home = folder / "home"
	home.mkdir()
	target = home / ".config" / "linda" / "addons" / facts["addon"]
	env = {n: v for n, v in os.environ.items() if not n.startswith(("XDG_CONFIG", "XDG_DATA_HOME", "XDG_STATE"))} | {"HOME": str(home)}
	started = []

	def opens():
		print("    the menu entry:", title, flush=True)
		started.append(start([str(package / "bin" / words[0]), *words[1:]], env, folder / "setup.txt"))
		assert wait(lambda: run("xdotool", "getactivewindow", "getwindowname") == title, 30), text(folder / "setup.txt")

	def ends(code):
		assert wait(lambda: started[-1].poll() is not None, 10), "the window did not close"
		assert started[-1].returncode == code, started[-1].returncode
		assert not text(folder / "setup.txt"), text(folder / "setup.txt")

	print("It is put in.")
	reader.after(opens, title, f"{name} {facts['version']} is now in Linda for you", "press Linda Q", "choose Restart", facts["after"], "Close", "button")
	assert (target / "manifest.ini").exists()
	reader.after(lambda: key("Tab"), f"Take {name} out of Linda", "button")
	reader.after(lambda: key("Tab"), "Close", "button")
	key("Return")
	ends(0)
	print("It is taken out with the second button.")
	reader.after(opens, f"{name} {facts['version']} was put into Linda again")
	reader.after(lambda: key("Tab"), f"Take {name} out of Linda", "button")
	gone = f"{name} was taken out of Linda" if not (target / "installTasks.py").exists() else f"{name} goes when Linda starts the next time"
	reader.after(lambda: key("space"), gone, "Close", "button")
	key("Escape")
	ends(0)
	if (target / "installTasks.py").exists():
		subprocess.run(["rm", "-r", str(target)], check=True)
	assert not target.exists()
	print("A copy somebody else put there is asked about, and Escape leaves it alone.")
	target.mkdir(parents=True)
	(target / "manifest.ini").write_text(f"name = {facts['addon']}\nversion = 0.1\n")
	question = (title, f"There is already a {name}, 0.1", "this command did not put it there", "Replace it", "Keep it", "button")
	reader.after(opens, *question)
	reader.after(lambda: key("Escape"), "Nothing was changed", "Close", "button")
	key("Return")
	ends(1)
	assert "0.1" in text(target / "manifest.ini")
	print("And Replace it replaces it.")
	reader.after(opens, *question)
	reader.after(lambda: key("Tab"), "Replace it", "button")
	reader.after(lambda: key("Return"), f"{name} {facts['version']} is now in Linda for you", "The copy that was there is now in")
	key("Return")
	ends(0)
	assert reader.process.poll() is None, "the screen reader ended"
	print("all passed")


main()
