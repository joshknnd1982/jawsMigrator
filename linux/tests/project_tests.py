# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.
"""The project's own tests, unchanged, on Linux, with the assistant as it runs there (make_addon.py --for-tests).

	python3 linux/tests/project_tests.py [PATTERN]

The tests were written for Windows, and some are about Windows itself: its registry, its programs, its paths with \\.
NOT_HERE names those, each with the reason, and they are left out. Every other test must pass, and one in the list that
passes all the same is a mistake in the list, and fails.
"""

import fnmatch
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

#: ``{the reason: names of tests, as unittest gives them (test_file.Class.test), with * for any text}``
NOT_HERE: dict = {}


def cases(suite):
	for one in suite:
		if isinstance(one, unittest.TestSuite):
			yield from cases(one)
		else:
			yield one


def reasonFor(name: str) -> str:
	return next((reason for reason, patterns in NOT_HERE.items() if any(fnmatch.fnmatchcase(name, pattern) for pattern in patterns)), "")


class Result(unittest.TextTestResult):
	bad = 0

	def addError(self, test, err):
		super().addError(test, err)
		print("BAD", test.id(), str(err[1]).strip().splitlines()[-1:][0][:300] if str(err[1]).strip() else err[0].__name__, flush=True)

	def addFailure(self, test, err):
		super().addFailure(test, err)
		print("BAD", test.id(), " ".join(str(err[1]).split())[:300], flush=True)


def main(pattern: str = "test_*.py") -> int:
	with tempfile.TemporaryDirectory(prefix="jawsMigrator-tests-") as folder:
		tree = Path(folder, "tree")
		subprocess.run([sys.executable, str(ROOT / "linux" / "make_addon.py"), "--for-tests", str(tree)], check=True)
		os.chdir(tree)
		sys.path.insert(0, str(tree / "tests"))
		found = list(cases(unittest.defaultTestLoader.discover(str(tree / "tests"), pattern)))
		here, left = unittest.TestSuite(), {}
		for case in found:
			reason = reasonFor(case.id())
			if reason:
				left.setdefault(reason, []).append(case.id())
			else:
				here.addTest(case)
		result = unittest.TextTestRunner(verbosity=1, resultclass=Result).run(here)
		for reason, names in left.items():
			print(f"Left out, {len(names)} tests: {reason}")
		print(f"{result.testsRun} tests ran, {len(result.failures) + len(result.errors)} of them failed; {len(result.skipped)} skipped themselves; {sum(map(len, left.values()))} left out.")
		return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
	sys.exit(main(*sys.argv[1:]))
