# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.
"""The setup command as somebody uses it: it puts the add-on in, updates it, takes it out, and leaves alone what is not its own.

	python3 linux/tests/test_setup.py PACKAGE COMMAND

PACKAGE is the installed package, COMMAND the name of its command. Everything is done in a home folder of the test's own.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PACKAGE, COMMAND = Path(sys.argv.pop(1)).resolve(), sys.argv.pop(1)
FACTS = json.loads(next((PACKAGE / "share" / "linda" / "setup").glob("*.json")).read_text(encoding="utf-8"))
SOURCE = PACKAGE / "share" / "linda" / "addons" / FACTS["addon"]
#: Linda takes it out itself, and lets it put things back first.
LINDA_REMOVES = (SOURCE / "installTasks.py").exists()


def tree(folder):
	"""Every file in it with what it holds, without the command's own mark."""
	return {
		str(path.relative_to(folder)): path.read_bytes()
		for path in sorted(folder.rglob("*"))
		if path.is_file() and path.name != "." + COMMAND
	}


class SetupTest(unittest.TestCase):
	def setUp(self):
		folder = tempfile.TemporaryDirectory()
		self.addCleanup(folder.cleanup)
		self.home = Path(folder.name)
		self.linda = self.home / ".config" / "linda"
		self.target = self.linda / "addons" / FACTS["addon"]
		self.state = self.linda / "addonsState.json"

	def run_(self, *options, answer="", code=0):
		env = {name: value for name, value in os.environ.items() if not name.startswith("XDG_")}
		done = subprocess.run(
			[str(PACKAGE / "bin" / COMMAND), *options], input=answer, capture_output=True, text=True, check=False,
			env={**env, "HOME": str(self.home)})
		self.assertEqual((done.returncode, done.stderr), (code, ""), done.stdout)
		print("  " + " ".join((COMMAND, *options)) + ": " + done.stdout.strip())
		return done.stdout

	def listed(self, category="pendingRemovesSet"):
		return json.loads(self.state.read_text()).get(category) if self.state.exists() else None

	def test_puts_it_in_and_takes_it_out(self):
		self.assertIn("is not in Linda for you", self.run_("--status"))
		said = self.run_()
		self.assertIn(f"{FACTS['title']} {FACTS['version']} is now in Linda for you.", said)
		self.assertIn("Restart Linda", said)
		self.assertEqual(tree(SOURCE), tree(self.target))
		for path in [self.target, *self.target.rglob("*")]:
			self.assertTrue(os.access(path, os.W_OK), f"{path} belongs to the person and cannot be written to")
		self.assertEqual(["addons"], sorted(path.name for path in self.linda.iterdir()))
		self.assertIn("put there by this command", self.run_("--status"))
		self.assertIn("was put into Linda again", self.run_())
		(self.target / "left-behind.py").write_text("")
		manifest = self.target / "manifest.ini"
		manifest.chmod(0o644)
		manifest.write_text(manifest.read_text().replace(f"version = {FACTS['version']}", "version = 0.9"))
		self.assertIn(f"was updated in Linda, from 0.9 to {FACTS['version']}", self.run_())
		self.assertEqual(tree(SOURCE), tree(self.target))
		self.state.write_text(json.dumps({"disabledAddons": ["Another"], "backCompatToAPIVersion": [2026, 1, 0]}))
		self.run_("--remove")
		if LINDA_REMOVES:
			self.assertEqual([FACTS["addon"]], self.listed())
			self.assertTrue(self.target.exists())
			self.assertIn("goes when Linda starts the next time", self.run_("--status"))
			self.assertIn("is now in Linda for you", self.run_())
			self.assertEqual([], self.listed())
		else:
			self.assertFalse(self.target.exists())
			self.assertIn("nothing to take out", self.run_("--remove"))
		self.assertEqual(["Another"], self.listed("disabledAddons"))
		self.assertEqual([2026, 1, 0], self.listed("backCompatToAPIVersion"))

	def test_leaves_the_copy_of_somebody_else_alone(self):
		self.target.mkdir(parents=True)
		(self.target / "manifest.ini").write_text(f"name = {FACTS['addon']}\nversion = 0.1\n")
		self.assertIn("this command did not put it there", self.run_("--status"))
		self.assertIn("Nothing was changed.", self.run_(code=1))
		self.assertIn("Nothing was changed.", self.run_(answer="no\n", code=1))
		self.assertIn("did not put", self.run_("--remove", code=1))
		self.assertEqual(["manifest.ini"], os.listdir(self.target))
		said = self.run_(answer="yes\n")
		self.assertIn("is now in Linda for you", said)
		self.assertEqual(tree(SOURCE), tree(self.target))
		kept = next((self.home / ".local" / "share" / COMMAND).iterdir())
		self.assertIn(str(kept), said)
		self.assertIn("version = 0.1", (kept / "manifest.ini").read_text())

	def test_says_that_it_is_switched_off(self):
		self.linda.mkdir(parents=True)
		self.state.write_text(json.dumps({"disabledAddons": [FACTS["addon"]]}))
		self.assertIn("switched off in Linda's add-on store", self.run_())

	def test_help_and_a_wrong_option(self):
		self.assertIn("--remove", self.run_("--help"))
		self.assertIn("There is no option --what", self.run_("--what", code=2))
		self.assertFalse(self.linda.exists())


if __name__ == "__main__":
	unittest.main(verbosity=2)
