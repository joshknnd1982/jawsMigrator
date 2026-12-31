#!/usr/bin/env python3
# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.
"""Puts an add-on into Linda, the screen reader of Sona Linux, for the person who runs it, updates it, or takes it out.

The add-on and the words that are its own are in the file FACTS names. In a terminal, everything it says is one plain line
after another. The entry in the applications menu starts it with --window, and then it says the same in a small window.

A copy it made has a mark in it (MARK). A copy without that mark was put there by something else, by Linda's add-on store, by
Sona Manager or by hand: it is replaced only after a yes, and it is kept, not deleted.
"""

import json
import os
import shutil
import sys
import tempfile
import time

#: The file with the facts of the add-on: addon, title, command, version, source, after, kept and gone. The package names it.
FACTS = os.environ.get("LINDA_SETUP_FACTS", "@facts@")
#: The categories of Linda's own list of add-ons (addonStore/models/status.py) that say an add-on is about to go or is off.
GOING, OFF = "pendingRemovesSet", ("disabledAddons", "pendingDisableSet")


class Setup:
	"""ask: asks a question and answers whether it was a yes."""

	def __init__(self, facts, ask):
		self.ask = ask
		self.addon, self.title, self.command = facts["addon"], facts["title"], facts["command"]
		self.version, self.source = facts["version"], facts["source"]
		#: What to do once Linda is restarted, what stays when the add-on goes, and what happens as it goes.
		self.after, self.kept, self.gone = facts["after"], facts["kept"], facts.get("gone", "")
		home = os.path.expanduser("~")

		def folder(variable, default):
			given = os.environ.get(variable, "")
			return given if os.path.isabs(given) else os.path.join(home, default)
		self.linda = os.path.join(folder("XDG_CONFIG_HOME", ".config"), "linda")
		self.data = os.path.join(folder("XDG_DATA_HOME", os.path.join(".local", "share")), self.command)
		self.target = os.path.join(self.linda, "addons", self.addon)
		self.mark = "." + self.command

	# What is there

	def isThere(self):
		return os.path.lexists(self.target)

	def isOurs(self):
		return os.path.isdir(self.target) and not os.path.islink(self.target) and os.path.isfile(os.path.join(self.target, self.mark))

	def versionThere(self):
		try:
			with open(os.path.join(self.target, "manifest.ini"), encoding="utf-8") as f:
				for line in f:
					key, sign, value = line.partition("=")
					if sign and key.strip() == "version":
						return value.strip().strip("\"'")
		except (OSError, UnicodeError):
			pass
		return "of an unknown version"

	# Linda's own list of add-ons, which says which are off and which go when Linda starts

	def _state(self):
		try:
			with open(os.path.join(self.linda, "addonsState.json"), encoding="utf-8") as f:
				state = json.load(f)
		except (OSError, ValueError):
			return {}
		return state if isinstance(state, dict) else {}

	def _isListed(self, category):
		return self.addon.lower() in (str(name).lower() for name in self._state().get(category) or ())

	def _list(self, category, wanted):
		"""Put the add-on on one of the lists, or take it off. The rest of the file stays as it is."""
		state = self._state()
		names = [name for name in state.get(category) or () if str(name).lower() != self.addon.lower()]
		if wanted:
			names.append(self.addon)
		elif not self._isListed(category):
			return
		state[category] = names
		handle, new = tempfile.mkstemp(prefix="addonsState-", dir=self.linda)
		with os.fdopen(handle, "w", encoding="utf-8") as f:
			json.dump(state, f)
		os.replace(new, os.path.join(self.linda, "addonsState.json"))

	def isGoing(self):
		return self.isThere() and self._isListed(GOING)

	# What can be done. Each gives whether it was done, and what to say.

	def status(self):
		package = f"This package has version {self.version}."
		if not self.isThere():
			return True, f"{self.title} is not in Linda for you. {package} To put it there, run: {self.command}"
		if self.isGoing():
			return True, f"{self.title} {self.versionThere()} goes when Linda starts the next time. {package}"
		if self.isOurs():
			return True, f"{self.title} {self.versionThere()} is in Linda for you, put there by this command. {package}"
		return True, f"{self.title} {self.versionThere()} is in Linda for you, but this command did not put it there. It is in {self.target}. {package}"

	def install(self):
		kept = ""
		if self.isThere() and not self.isOurs():
			question = (
				f"There is already a {self.title}, {self.versionThere()}, in {self.target}, and this command did not put it there. "
				f"Replace it with version {self.version}? The copy that is there is kept in another folder.")
			if not self.ask(question):
				return False, "Nothing was changed."
			kept = os.path.join(self.data, time.strftime("replaced-%Y%m%d-%H%M%S"))
		before, going = self.versionThere() if self.isOurs() else "", self.isGoing()
		os.makedirs(os.path.dirname(self.target), exist_ok=True)
		# Made whole beside the add-ons first, and then put in place, so that Linda never finds half of it.
		work = tempfile.mkdtemp(prefix=self.command + "-", dir=self.linda)
		try:
			new = os.path.join(work, "new")
			# copyfile: what is in the Nix store may not be written to, and the copy must be the person's own.
			shutil.copytree(self.source, new, copy_function=shutil.copyfile)
			for folder, _folders, _names in os.walk(new):
				os.chmod(folder, 0o755)
			with open(os.path.join(new, self.mark), "w", encoding="utf-8") as f:
				f.write(self.source + "\n")
			if kept:
				os.makedirs(self.data, exist_ok=True)
				shutil.move(self.target, kept)
			elif self.isThere():
				os.replace(self.target, os.path.join(work, "old"))
			os.replace(new, self.target)
		finally:
			shutil.rmtree(work, ignore_errors=True)
		self._list(GOING, False)
		if before and before != self.version:
			said = f"{self.title} was updated in Linda, from {before} to {self.version}."
		elif before and not going:
			said = f"{self.title} {self.version} was put into Linda again."
		else:
			said = f"{self.title} {self.version} is now in Linda for you."
		if kept:
			said += f" The copy that was there is now in {kept}."
		if any(self._isListed(category) for category in OFF):
			said += f" It is switched off in Linda's add-on store. Switch it on there: press Linda+N, then Tools, then Add-on store, and choose Enable for {self.title}."
		return True, f"{said} Restart Linda to use it: press Linda+Q, choose Restart, and press Enter. {self.after}"

	def remove(self):
		if not self.isThere():
			return True, f"{self.title} is not in Linda for you, so there is nothing to take out."
		if not self.isOurs():
			return False, (
				f"This command did not put the {self.title} in {self.target} there, so it is not taken out. "
				"Take it out where it was put in: in Linda's add-on store, or in Sona Manager.")
		if os.path.isfile(os.path.join(self.target, "installTasks.py")):
			# Linda takes it out itself as it starts, and first lets it put back what it changed.
			self._list(GOING, True)
			return True, f"{self.title} goes when Linda starts the next time. {self.gone} To do it now, press Linda+Q, choose Restart, and press Enter."
		shutil.rmtree(self.target)
		for category in (GOING, *OFF):
			self._list(category, False)
		return True, f"{self.title} was taken out of Linda. It is gone when Linda starts the next time. {self.kept}"


def usage(setup):
	return f"""{setup.command}: {setup.title} {setup.version} for the screen reader Linda.

Without an option it puts {setup.title} into Linda for you, or updates the copy it put there before.
  --remove   take {setup.title} out of Linda again
  --status   say whether {setup.title} is in Linda for you, and which version
  --yes      answer its question with yes
  --window   say it in a window, as the entry in the applications menu does
  --help     this text"""


def agreed(question):
	"""A yes in words. Nothing else is one, and where nobody can answer it is a no."""
	try:
		return input(question + " Type yes and press Enter, or only press Enter for no: ").strip().lower() in ("yes", "y")
	except EOFError:
		print()
		return False


def showWindow(facts, action):
	"""Do it, and say it in a window."""
	import gi

	gi.require_version("Gtk", "3.0")
	from gi.repository import GLib, Gtk

	GLib.set_prgname(facts["command"])
	title = f"Add {facts['title']} to Linda"

	def box(text, kind, *buttons, chosen):
		"""A small window with a text and buttons, the chosen one with the focus. Which one was pressed."""
		window = Gtk.MessageDialog(message_type=kind, text=text, title=title, icon_name="preferences-desktop-accessibility")
		# GTK calls such a window only Information or Question to a screen reader.
		window.get_accessible().set_name(title)
		for number, label in enumerate(buttons, 1):
			window.add_button(label, number)
		window.set_default_response(chosen)
		window.get_widget_for_response(chosen).grab_focus()
		window.set_position(Gtk.WindowPosition.CENTER)
		answer = window.run()
		window.destroy()
		while Gtk.events_pending():
			Gtk.main_iteration()
		return answer

	setup = Setup(facts, lambda question: box(question, Gtk.MessageType.QUESTION, "_Keep it", "_Replace it", chosen=1) == 2)
	done, said = run(setup, action)
	while box(
		said, Gtk.MessageType.INFO if done else Gtk.MessageType.WARNING, "_Close",
		*([f"_Take {setup.title} out of Linda"] if setup.isOurs() and not setup.isGoing() else []), chosen=1) == 2:
		done, said = run(setup, Setup.remove)
	return done


def run(setup, action):
	"""What came of an action, an error of the system in words included."""
	if hasattr(os, "geteuid") and os.geteuid() == 0:
		return False, "Run this as yourself and not as the administrator, without sudo: add-ons belong to one person."
	try:
		return action(setup)
	except OSError as e:
		return False, f"That did not work: {e.strerror or e}. The file or folder is {e.filename or 'not known'}."


def main(options):
	with open(FACTS, encoding="utf-8") as f:
		facts = json.load(f)
	action, window, ask = Setup.install, False, agreed
	setup = Setup(facts, lambda question: ask(question))
	for option in options:
		if option == "--remove":
			action = Setup.remove
		elif option == "--status":
			action = Setup.status
		elif option == "--yes":
			def ask(_question):
				return True
		elif option == "--window":
			window = True
		elif option in ("--help", "-h"):
			print(usage(setup))
			return 0
		else:
			print(f"There is no option {option}.\n{usage(setup)}")
			return 2
	if window:
		return 0 if showWindow(facts, action) else 1
	done, said = run(setup, action)
	print(said)
	return 0 if done else 1


if __name__ == "__main__":
	sys.exit(main(sys.argv[1:]))
