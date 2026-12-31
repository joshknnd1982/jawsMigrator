#!/usr/bin/env python3
# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.

"""Lays out the JAWS Migration Assistant as an add-on for Linda, the screen reader of Sona Linux.

  python3 linux/make_addon.py OUT
  python3 linux/make_addon.py --for-tests OUT

OUT becomes the add-on's folder. The program is the one for NVDA on Windows, with the package ``onlinux`` in it (what works
in another way on Linux), without the parts that belong to Windows (``onlinux/leftOff.py`` names them), and with its words
for Linda (``words.py``). The manifest gets the line "platforms = windows, linux", which Linda needs to load an add-on, and
the version of NVDA that Linda is made from. The help is Linda's guide, linux/README.md, and beside it the whole guide of the
assistant for NVDA on Windows. Making it needs the Python package markdown, as build.py does.

With --for-tests, OUT gets the folders addon and tests as they are, with ``onlinux`` in its place and every word unchanged,
so that the project's own tests can run on Linux.
"""

from __future__ import annotations

import ast
import html
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import words  # noqa: E402

PROGRAM = Path("globalPlugins", "jawsMigrator")
PLATFORMS = "platforms = windows, linux"
#: The version of NVDA whose source Linda is, and with which the assistant is tested on Linux.
LINDA_IS = "2026.3"
SUMMARY = (
	"Brings a JAWS user's settings from Windows into Linda: Settings Center options, voice profiles and voice aliases, speech and "
	"sound schemes, dictionaries, punctuation, keystrokes for each keyboard layout, and JAWS sounds, mapped strictly to their "
	"equivalents. The JAWS settings are read from a Windows drive, or from a folder or zip file copied from Windows. You choose "
	"exactly what comes over. Linda's settings, add-ons and add-on settings are backed up first, and JAWS is never changed. It also "
	"brings JAWS's speech history, notification history, QuickSettings and other commands to Linda."
)
STYLE = (
	"<style>body{font-family:sans-serif;max-width:60em;margin:1em auto;padding:0 1em;line-height:1.5}"
	"table{border-collapse:collapse}th,td{border:1px solid #888;padding:.3em .6em;text-align:left;vertical-align:top}"
	"code{font-family:monospace}</style>"
)


def copyTree(source: Path, target: Path) -> None:
	shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"), dirs_exist_ok=True, copy_function=shutil.copyfile)
	for folder in [target, *(path for path in target.rglob("*") if path.is_dir())]:
		folder.chmod(0o755)


def read(path: Path) -> str:
	return path.read_text(encoding="utf-8")


def write(path: Path, text: str) -> None:
	path.parent.mkdir(parents=True, exist_ok=True)
	path.write_text(text, encoding="utf-8", newline="\n")


def leftOff() -> list:
	"""The names in LEFT_OFF of onlinux/leftOff.py, read without running it: it belongs to the add-on, not to this program."""
	for node in ast.parse(read(HERE / "onlinux" / "leftOff.py")).body:
		if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "LEFT_OFF":
			return [key.value for key in node.value.keys]
	sys.exit("onlinux/leftOff.py has no LEFT_OFF")


def once(text: str, pattern: str, new: str) -> str:
	text, count = re.subn(pattern, lambda match: new, text, flags=re.MULTILINE | re.DOTALL)
	if count != 1:
		sys.exit(f"The manifest was expected to have this once, and has it {count} times: {pattern}")
	return text


def manifest(text: str) -> str:
	if re.search(r"^platforms\s*=", text, re.MULTILINE):
		sys.exit("The manifest names platforms already.")
	version = re.search(r"^version = .*$", text, re.MULTILINE)
	text = once(text, r"^version = [^\n]*$", f"{version[0]}\n{PLATFORMS}")
	text = once(text, r"^lastTestedNVDAVersion = [^\n]*$", f"lastTestedNVDAVersion = {LINDA_IS}")
	text = once(text, r'^description = """.*?"""$', f'description = """{SUMMARY}"""')
	# The list of changes is about NVDA on Windows, version by version; the guide says where to read it.
	return once(text, r'^changelog = """.*?"""$', 'changelog = """The changes of each version are in the guide: Linda menu, Tools, JAWS Migration Assistant, Help."""')


def page(title: str, text: str) -> str:
	import markdown

	body = markdown.markdown(text, extensions=["tables", "fenced_code", "toc"], output_format="html")
	return (
		f'<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<title>{html.escape(title)}</title>\n{STYLE}\n</head>\n'
		f"<body>\n{body}\n</body>\n</html>\n"
	)


def make(out: Path) -> None:
	copyTree(ROOT / "addon", out)
	program = out / PROGRAM
	for name in leftOff():
		file = program / f"{name}.py"
		if not file.is_file():
			sys.exit(f"{file.name} is to be left out, and is not there")
		file.unlink()
	seen = set()
	for file in sorted(program.rglob("*.py")):
		name = file.relative_to(program).as_posix()
		seen.add(name)
		write(file, words.change(name, read(file)))
	if missing := set(words.PIECES) - seen:
		sys.exit(f"words.py has words for files that are not in the add-on: {sorted(missing)}")
	copyTree(HERE / "onlinux", program / "onlinux")
	# From its text, as nothing of the add-on is compiled here.
	for file in program.rglob("*.py"):
		ast.parse(read(file), str(file))
	write(out / "manifest.ini", manifest(read(out / "manifest.ini")))
	write(out / "doc" / "en" / "readme.html", page("JAWS Migration Assistant for Linda", read(HERE / "README.md").replace("../README.md", "nvda.html")))
	write(out / "doc" / "en" / "nvda.html", page("JAWS Migration Assistant for NVDA on Windows", read(ROOT / "README.md")))


def makeForTests(out: Path) -> None:
	copyTree(ROOT / "addon", out / "addon")
	copyTree(ROOT / "tests", out / "tests")
	copyTree(HERE / "onlinux", out / "addon" / PROGRAM / "onlinux")
	for name in ("README.md", "build.py", "LICENSE", "NOTICE.md"):
		if (ROOT / name).is_file():
			shutil.copyfile(ROOT / name, out / name)


if __name__ == "__main__":
	options = sys.argv[1:]
	forTests = options[:1] == ["--for-tests"]
	if len(options) != (2 if forTests else 1):
		sys.exit("usage: make_addon.py [--for-tests] OUT")
	(makeForTests if forTests else make)(Path(options[-1]))
