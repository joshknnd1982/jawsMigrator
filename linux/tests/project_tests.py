# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.
"""The project's own tests, unchanged, on Linux, with the assistant as it runs there (make_addon.py --for-tests).

	python3 linux/tests/project_tests.py [PATTERN]

The tests were written for Windows, and some are about Windows itself or about a part of the assistant that Linda does
without. LEFT_OFF and NOT_HERE name those, each with the reason, and they are left out. Every other test must pass.
"""

import fnmatch
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

#: The tests of the parts that Linda does without: ``{the part, as onlinux/leftOff.py has it with the reason: names of
#: tests, as unittest gives them (test_file.Class.test), with * for any text}``
LEFT_OFF = {
	"outlookRows": ["test_v122_outlookRows.*"],
	"outlookPages": ["test_v124_outlookPages.*"],
	"outlookPictures": ["test_v144_outlookPictures.*"],
	"outlookMessages": [
		"test_v125_outlookMessages.*", "test_v126_outlookOpen.*", "test_v127_outlookRead.*", "test_v127_readOnOpenUpgrade.*", "test_v152_messageWindows.*",
		"test_v150_quickSettingsFollowUp.ReadingOnOpenTests.*", "test_v150_quickSettingsFollowUp.SpaceInTheTreeTests.test_theTestersMessageAutomaticallyReadInOutlook",
		"test_v142_quickSettings.ChoiceTests.test_everyChoiceSetsSomething", "test_v142_quickSettings.ChoiceTests.test_messagesAutomaticallyReadIsTheAssistants",
		"test_v142_quickSettings.ChoiceTests.test_twoChoicesAreNeverTheSameUnlessJawsHasOneWordForTwo", "test_v142_quickSettings.LiveJawsTests.test_outlookModern*",
		"test_v142_quickSettings.SavingTests.test_*essage*",
	],
	"outlookStatusBar": ["test_v129_outlookStatusBar.*"],
	"outlookFocus": ["test_v111_fixes.OutlookFocusTests.*"],
	"unlabeledLinks": ["test_v149_issue42Logs", "test_v149_unlabeledLinks", "test_v153_outlookLookups"],
	"driveLetters": [
		"test_v110_fixes.ReloadSymbolsTests.test_rule_for_times_stays", "test_v115_fixes.DriveLetter*", "test_v116_fixes.DriveLetterBeforeDictionariesTests.*",
		"test_v116_fixes.SpeechGuardTests.*",
	],
	"startupFocus": ["test_v118_fixes.StartupFocusTests.*", "test_v128_startupFocus.StartTests.*"],
	"trayEnter": ["test_v161_trayEnter.*"],
	"trayChanges": ["test_v19_fixes.TrayTests.*"],
	"trayList": ["test_v162_trayList.*", "test_v163_trayListReveal.*"],
	"edgeAnnouncements": ["test_v138_edgeAnnouncements.*"],
	"documentPolling": ["test_v115_documents.*", "test_v138_dialogText.*"],
	"listBounds": ["test_v124_listBounds.*"],
	"profileSwitches": ["test_v134_profileSwitches.*", "test_v135_emoticonsFixed.*"],
	"documentValues": ["test_v123_documentValues.*"],
	"typingWatch": ["test_v119_fixes.TypingTests.*"],
	"duckingToggle": [
		"test_v139_notificationHistory.DuckingTests.*", "test_v139_notificationHistory.CommandTests.test_*uck*", "test_v156_evenSpeech.DuckingTests.*",
		# The help of the keys after NVDA+Shift+J, word for word, with that key in it.
		"test_v136_layerHelp.TheHelp*",
	],
	"backspaceEcho": ["test_v113_fixes.BackspaceEchoTests.*"],
	"emptyAlerts": ["test_v121_alerts.*"],
	"browseSentences": ["test_v138_browseSentences.*"],
	"innerControls": ["test_v160_innerControls.*"],
	"pageReady": ["test_v145_pageReady.*"],
	# The settings panel hides the check boxes of all these parts, so they can't be checked.
	"": [f"test_dialogs.SettingsPanelTests.test_{name}*SavedAndApplied" for name in (
		"activateInnerControls", "backspaceInSlowPrograms", "documentsWithout", "driveLetterLikeJaws", "outlook", "pageReadyForEveryPage", "quickProfileSwitches",
		"quietColumnsReviewListBounds", "quietEmptyAlerts", "quietLeftOutlookMessage", "quietTrayIcons", "trayEnter", "trayList",
	)],
}

#: The other tests that are not for Linux: ``{the reason: names of tests}``
NOT_HERE = {
	"It is about a window of File Explorer. The file manager here is Caja (test_jawsmigrator.py).": ["test_v114_fixes.ListPositionTests.*"],
	"Linda ends in another way than NVDA on Windows (test_jawsmigrator.py).": ["test_v137_exitMessage.ExitTests.*", "test_v137_exitMessage.ExitDialogTests.*"],
	"Linda's own class has these methods, and the assistant goes on to them.": ["test_v134_pageFirstLine.*.test_aClassWithItsOwnIsLeftAlone", "test_v136_firstLine.*.test_aClassWithItsOwnIsLeftAlone"],
	"It counts the browsers, and Chromium is one more here.": ["test_v136_backForward.*.test_browsers", "test_integration_fixes.AppProfileTests.test_only_programs_nvda_can_recognize"],
	"It is about paths with a drive letter; test_onlinux_windowsFiles.py has the same for paths here.": ["test_core.SafetyTests.test_jaws_folders_refused"],
	"It locks a file by making it read-only, which does not keep Linux from replacing it.": ["test_integration_fixes.RestoringNvdaSoundsTests.test_backs_up_first_and_keeps_what_could_not_be_taken_out"],
	"Linda has another test for content that is being recognized.": ["test_v1*.RefusalTests.test_whileNvdaRecognizesContent"],
	"Linda plays the person's sound theme, so a sound is known by its name, not by its folder.": ["test_v14_fixes.ExitSoundTests.test_recognises_nvdas_screen_curtain_off_sound"],
}


def standIns() -> None:
	"""What the tests' files take from Windows, or from Linda, as they are loaded. A test that really calls Windows still fails."""
	import ctypes
	import types

	def windows(*_types, **_options):
		def prototype(_function=None, *_more):
			return lambda *arguments: 0

		return prototype

	class Library:
		def __init__(self, *_arguments, **_options):
			pass

		def __getattr__(self, name):
			if name.startswith("__"):
				raise AttributeError(name)
			function = types.SimpleNamespace(argtypes=None, restype=None)
			setattr(self, name, function)
			return function

	ctypes.WINFUNCTYPE = windows
	ctypes.WinDLL = Library
	ctypes.windll = types.SimpleNamespace(**{name: Library() for name in ("user32", "kernel32", "version", "shell32", "ole32", "oleacc")})
	# Linda's own word on whether this desktop has its screen curtain: it does, in the tests.
	features = types.ModuleType("platformFeatures")
	features.Feature = types.SimpleNamespace(SCREEN_CURTAIN="screenCurtain")
	features.isSupported = lambda feature: True
	sys.modules["platformFeatures"] = features


def cases(suite):
	for one in suite:
		if isinstance(one, unittest.TestSuite):
			yield from cases(one)
		else:
			yield one


def reasonFor(name: str, table: dict) -> str | None:
	"""The key of ``table`` that names the test ``name``, or None. A file that can't be loaded is a test of its own."""
	name = name.removeprefix("unittest.loader._FailedTest.")
	return next((reason for reason, patterns in table.items() if any(fnmatch.fnmatchcase(name, pattern) or pattern == f"{name}.*" for pattern in patterns)), None)


def whyNot(name: str) -> str:
	part = reasonFor(name, LEFT_OFF)
	return reasonFor(name, NOT_HERE) or "" if part is None else f"Linda does without {part or 'some parts, so their check boxes are hidden'} (onlinux/leftOff.py)."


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
		shutil.copyfile(ROOT / "linux" / "tests" / "webOfNvda.py", tree / "addon" / "globalPlugins" / "jawsMigrator" / "onlinux" / "web.py")
		standIns()
		os.chdir(tree)
		sys.path.insert(0, str(tree / "tests"))
		found = list(cases(unittest.defaultTestLoader.discover(str(tree / "tests"), pattern)))
		here, left = unittest.TestSuite(), {}
		for case in found:
			reason = whyNot(case.id())
			if reason:
				left.setdefault(reason, []).append(case.id())
			else:
				here.addTest(case)
		result = unittest.TextTestRunner(verbosity=1, resultclass=Result).run(here)
		for reason, names in left.items():
			print(f"Left out, {len(names)} tests: {reason}")
		print(f"{result.testsRun} tests ran, {len(result.failures) + len(result.errors)} of them failed; {len(result.skipped)} skipped themselves; {sum(map(len, left.values()))} left out.")
		os.chdir(ROOT)
		return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
	sys.exit(main(*sys.argv[1:]))
