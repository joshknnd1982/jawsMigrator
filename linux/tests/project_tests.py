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
		"test_v142_quickSettings.SavingTests.test_*essage*", "test_v142_quickSettings.SavingTests.test_theAssistantsOwnSettingIsSavedInItsState",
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
	"trayList": ["test_v162_trayList.*", "test_v163_trayListReveal.*"],
	"edgeAnnouncements": ["test_v138_edgeAnnouncements.*"],
	"documentPolling": ["test_v115_documents.*", "test_v138_dialogText.*", "test_v140_speechHistoryOpening.OpeningTests.*"],
	"listBounds": ["test_v124_listBounds.*"],
	"profileSwitches": ["test_v134_profileSwitches.*", "test_v135_emoticonsFixed.*"],
	"documentValues": ["test_v123_documentValues.*"],
	"typingWatch": ["test_v119_fixes.TypingTests.*"],
	"duckingToggle": [
		"test_v139_notificationHistory.DuckingTests.*", "test_v139_notificationHistory.CommandTests.test_*uck*",
		"test_v139_notificationHistory.CommandTests.test_theLayersKeys", "test_v156_evenSpeech.DuckingTests.*",
		# The help of the keys after NVDA+Shift+J, word for word, with that key in it.
		"test_v136_layerHelp.TheHelp*",
	],
	"backspaceEcho": ["test_v113_fixes.BackspaceEchoTests.*"],
	"emptyAlerts": ["test_v121_alerts.*"],
	"browseSentences": ["test_v138_browseSentences.*"],
	"pageReady": ["test_v145_pageReady.*"],
	# The settings panel hides the check boxes of all these parts, so they can't be checked.
	"": [f"test_dialogs.SettingsPanelTests.test_{name}*SavedAndApplied" for name in (
		"backspaceInSlowPrograms", "documentsWithout", "driveLetterLikeJaws", "outlook", "pageReadyForEveryPage", "quickProfileSwitches",
		"quietColumnsReviewListBounds", "quietEmptyAlerts", "quietLeftOutlookMessage", "trayEnter", "trayList",
	)],
}

#: The other tests that are not for Linux: ``{the reason: names of tests}``
NOT_HERE = {
	"It is about the windows that Windows has its system tray in. Here it is MATE's panel (test_jawsmigrator.py).": ["test_v19_fixes.TrayTests.*"],
	"It is about a window of File Explorer. The file manager here is Caja (test_jawsmigrator.py).": ["test_v114_fixes.ListPositionTests.*"],
	"Linda ends in another way than NVDA on Windows (test_jawsmigrator.py).": [
		"test_v137_exitMessage.ExitTests.*", "test_v137_exitMessage.ExitDialogTests.*", "test_v137_exitMessage.NvdasSpeechTests.test_aKeyStopsItAndExits",
		"test_v137_exitMessage.NvdasSpeechTests.test_nvdasMenusExitIsSaidAgainAfterTheForegroundComesBack",
		"test_v137_exitMessage.NvdasSpeechTests.test_theExitKeySaysItToTheEndThenExits",
	],
	"It reads the Elements List through Windows's own accessibility, MSAA (test_jawsmigrator.py does it in Linda).": [
		"test_v119_fixes.LevelTests.*", "test_v120_fixes.RefilledListTests.*",
	],
	"It reads a text box with messages of Windows (test_jawsmigrator.py does it in Linda).": [
		"test_v129_speechHistory.ViewerTests.test_500LongLines", "test_v129_speechHistory.ViewerTests.test_hAgainShowsWhatIsNewInTheSameWindow",
		"test_v129_speechHistory.ViewerTests.test_hShowsItOnTheMostRecentLine", "test_v140_speechHistoryOpening.RealWindowTests.test_itsTextBoxIsAWin32TextField",
	],
	"It is about the numbers that Windows gives its windows. Here the assistant knows the window itself.": [
		"test_v140_speechHistoryOpening.RealWindowTests.test_theWindowsHandlesWhileItIsOpen", "test_v140_speechHistoryOpening.RealWindowTests.test_knownBeforeTheWindowShows",
	],
	"It reads Windows's own clipboard, where lines end in another way (test_jawsmigrator.py does it in Linda).": [
		"test_v129_speechHistory.CommandTests.test_controlHCopiesAllOfItOneLineEach", "test_v129_speechHistory.ViewerTests.test_copyAllAndClear",
		"test_v130_appVersion.CommandTests.test_copy", "test_v130_appVersion.KeyTests.test_nvdasKeyStaysNvdas",
	],
	"It asks Windows for the keyboard layout (test_jawsmigrator.py presses the key in Linda).": ["test_v129_speechHistory.JawsTests.test_questionMarkIsSlashWithShiftInNvda"],
	"It finds the documents folder through Windows and its registry (test_jawsmigrator.py does it in Linda).": ["test_v121_logZip"],
	"It is about the version of Outlook or of Windows's own programs, which Windows tells. Here the package tells it (test_onlinux_parts.py).": [
		"test_v130_appVersion.CommandTests.test_aSecureScreen", "test_v130_appVersion.CommandTests.test_oncePressedSaysTheVersion",
		"test_v130_appVersion.KeyTests.test_takingNvdasKeys", "test_v130_appVersion.NewKeysTests.test_aMigrationThatTookNvdasKeys",
		"test_v130_appVersion.RealProgramTests.*", "test_v130_appVersion.TesterTests.*",
		"test_v132_inactiveKeys.TestersNvdaTests.test_aBindingForTheLaptopLayoutOnly", "test_v132_inactiveKeys.TestersNvdaTests.test_afterTheUpdate",
	],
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
	import itertools
	import types

	import wx

	def windows(*_types, **_options):
		def prototype(function=None, *_more):
			if callable(function):
				# A function of the test's own, which Windows would call.
				return function
			# Every process can be opened. Nothing else is known of one.
			return lambda *arguments: int(isinstance(function, tuple) and function[0] in ("OpenProcess", "CloseHandle"))

		return prototype

	# Windows on Linux have no number before they show, or never. The tests know a window by its number.
	numbers, byNumber = itertools.count(0x10000), {}

	def handleOf(window):
		if not hasattr(window, "_number"):
			window._number = next(numbers)
			byNumber[window._number] = window
		return window._number

	wx.Window.GetHandle = handleOf

	makeBox = wx.RadioBox.__init__

	def boxWithWords(self, *arguments, **options):
		makeBox(self, *arguments, **options)
		#: The choices with their access keys, which GTK leaves out when it is asked for them.
		self._words = options["choices"] if "choices" in options else (*arguments, *[()] * 6)[5]

	wx.RadioBox.__init__ = boxWithWords

	class Choice(wx.RadioButton):
		"""One button of a wx.RadioBox: a window of its own on Windows, and here a part of the box that wx has no window for."""

		def __init__(self, box, index):  # no window is made
			self.box, self.index = box, index

		def GetLabel(self):
			return self.box._words[self.index]

		def IsShown(self):
			return self.box.IsShown() and self.box.IsItemShown(self.index)

		def IsThisEnabled(self):
			return self.box.IsItemEnabled(self.index)

		def GetChildren(self):
			return ()

	def childrenOf(window):
		if isinstance(window, wx.RadioBox):
			if not hasattr(window, "_choices"):
				window._choices = [Choice(window, index) for index in range(window.GetCount())]
			return window._choices
		return window.GetChildren()

	def windowText(handle, buffer, _size):
		window = byNumber[handle]
		buffer.value = window.GetTitle() if isinstance(window, wx.TopLevelWindow) else window.GetLabel()
		return len(buffer.value)

	def className(handle, buffer, _size):
		window = byNumber[handle]
		buffer.value = "Button" if isinstance(window, (wx.Button, wx.CheckBox, wx.RadioButton)) else type(window).__name__
		return len(buffer.value)

	def style(handle, _which):
		"""What Windows's GetWindowLong(GWL_STYLE) says: shown, unavailable, and a button's kind."""
		window = byNumber[handle]
		return (0x10000000 if window.IsShown() else 0) | (0 if window.IsThisEnabled() else 0x08000000) | (9 if isinstance(window, wx.RadioButton) else 0)

	def children(handle, function, value):
		for child in childrenOf(byNumber[handle]):
			if function(handleOf(child), value):
				children(handleOf(child), function, value)
		return 1

	known = {"GetWindowTextW": windowText, "GetClassNameW": className, "GetWindowLongW": style, "EnumChildWindows": children}

	class Function:
		"""A function of Windows. What the tests set on it is kept; one that is not known cannot be called."""

		def __init__(self, name):
			self.name = name

		def __call__(self, *arguments):
			if self.name not in known:
				raise NotImplementedError(f"{self.name} is only in Windows")
			return known[self.name](*arguments)

	class Library:
		def __init__(self, *_arguments, **_options):
			pass

		def __getattr__(self, name):
			if name.startswith("__"):
				raise AttributeError(name)
			function = Function(name)
			setattr(self, name, function)
			return function

	ctypes.WINFUNCTYPE = windows
	ctypes.WinDLL = Library
	ctypes.WinError = lambda *_arguments: OSError("only in Windows")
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
