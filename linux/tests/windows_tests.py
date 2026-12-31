# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.
"""The project's own tests on Windows, for this version and for another one beside it (the main branch):

	python linux/tests/windows_tests.py [FOLDER OF THE OTHER VERSION]

A test that fails in both is not about what was changed for Linux; it is printed all the same. A few of the tests that wait for
a network connection fail now and then, in one version or in the other. So one that fails only in this version is run again by
itself, in both versions, and how often it fails is printed. It counts when it never passes in this version.
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AGAIN = 10


def run(folder: Path) -> tuple:
	print(f"\n===== The tests of {folder}", flush=True)
	done = subprocess.run([sys.executable, "-X", "utf8", "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py"], cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
	print(done.stdout[done.stdout.find("\n=====") :] if "\n=====" in done.stdout else done.stdout[-2000:], flush=True)
	ran = re.search(r"^Ran (\d+) tests", done.stdout, re.MULTILINE)
	return int(ran[1]) if ran else 0, set(re.findall(r"^(?:FAIL|ERROR): (.*)", done.stdout, re.MULTILINE))


def failuresOf(folder: Path, test: str) -> int:
	"""How often ``test``, by its whole name, fails when it is run by itself."""
	command = [sys.executable, "-X", "utf8", "-m", "unittest", test]
	return sum(subprocess.run(command, cwd=folder / "tests", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0 for _ in range(AGAIN))


def main() -> int:
	count, failed = run(ROOT)
	print(f"This version: {count} tests, {len(failed)} failed: {sorted(failed)}")
	if len(sys.argv) < 2:
		return 1 if failed or not count else 0
	otherCount, otherFailed = run(Path(sys.argv[1]).resolve())
	print(f"The other version: {otherCount} tests, {len(otherFailed)} failed: {sorted(otherFailed)}")
	print(f"Only in this version: {sorted(failed - otherFailed)}")
	never = []
	for name in sorted(failed - otherFailed):
		inside = re.search(r"\(([\w.]+)\)", name)
		if not inside:
			never.append(name)
			continue
		here, there = failuresOf(ROOT, inside[1]), failuresOf(Path(sys.argv[1]).resolve(), inside[1])
		print(f"{inside[1]}, run {AGAIN} times by itself: failed {here} times in this version, {there} times in the other")
		if here == AGAIN:
			never.append(name)
	return 1 if never or not count or count < otherCount else 0


if __name__ == "__main__":
	sys.exit(main())
