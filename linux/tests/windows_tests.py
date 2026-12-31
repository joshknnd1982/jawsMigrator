# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.
"""The project's own tests on Windows, for this version and for another one beside it (the main branch):

	python linux/tests/windows_tests.py [FOLDER OF THE OTHER VERSION]

A test that fails in both is not about what was changed for Linux; it is printed all the same.
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def run(folder: Path) -> tuple:
	print(f"\n===== The tests of {folder}", flush=True)
	done = subprocess.run([sys.executable, "-X", "utf8", "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py"], cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
	print(done.stdout[done.stdout.find("\n=====") :] if "\n=====" in done.stdout else done.stdout[-2000:], flush=True)
	ran = re.search(r"^Ran (\d+) tests", done.stdout, re.MULTILINE)
	return int(ran[1]) if ran else 0, set(re.findall(r"^(?:FAIL|ERROR): (.*)", done.stdout, re.MULTILINE))


def main() -> int:
	count, failed = run(ROOT)
	print(f"This version: {count} tests, {len(failed)} failed: {sorted(failed)}")
	if len(sys.argv) < 2:
		return 1 if failed or not count else 0
	otherCount, otherFailed = run(Path(sys.argv[1]).resolve())
	print(f"The other version: {otherCount} tests, {len(otherFailed)} failed: {sorted(otherFailed)}")
	print(f"Only in this version: {sorted(failed - otherFailed)}")
	return 1 if failed - otherFailed or not count or count < otherCount else 0


if __name__ == "__main__":
	sys.exit(main())
