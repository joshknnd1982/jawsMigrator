# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.

"""The assistant's own words, as they are true in Linda on Linux. ``make_addon.py`` puts them into the add-on.

Linda is NVDA's source brought to Linux, and it calls itself Linda in everything it says. The assistant's texts are in
English in its source and say NVDA, so on Windows they stay as they are, and here two things happen to a copy of them:

- ``PIECES``: phrases that are only true on Windows, each with what stands there instead. A phrase that is no longer in the
  source stops the build, so none can be left behind when the assistant changes.
- ``forLinda``: in every text, NVDA becomes Linda. Only texts are touched, never the names in the code, the notes for people
  who read it, the gestures ("kb:NVDA+...") and what is said about NVDA on Windows itself.
"""

from __future__ import annotations

import ast
import io
import re
import sys
import tokenize

#: What the assistant says about JAWS on the person's Windows computer, once the migration is finished.
_UNINSTALL = (
	'	"JAWS was not changed: the assistant only read your JAWS settings. "\n'
	'	"Now that they are in NVDA, you can uninstall JAWS yourself if you wish, from Windows Settings, Apps, Installed apps. "\n'
	'	"The assistant never uninstalls JAWS. Keep JAWS for a while if you like, to compare, or if you still need it for some programs."\n'
)

#: ``{file: [(what the source says, what it says for Linda)]}``. Each phrase stands in the file exactly once, or as often as
#: the number behind it says.
PIECES = {
	"__init__.py": [
		('"JAWS, Windows and NVDA versions on this computer."', '"versions: your JAWS settings, this computer and NVDA."'),
		('description="Reports the JAWS, Windows and NVDA versions found on this computer"', 'description="Reports the version your JAWS settings are from, and the versions of this computer\'s system and of NVDA"'),
		('or "JAWS is not installed"\n', 'or "No JAWS settings have been brought here yet"\n'),
		('"install ClassicSpeech, or update it to its newest version."', '"how to add ClassicSpeech, or to update it."'),
		('description="Installs ClassicSpeech, or updates it to its newest version, from GitHub"', 'description="Says how to add ClassicSpeech to NVDA, or how to update it"'),
		('"&Install or update ClassicSpeech..."', '"How to add or update &ClassicSpeech..."'),
		('"&Choose what to import..."', '"Choose what to &import..."'),
		('f"Windows: {facts.windows}.\\nNVDA: {facts.nvdaVersion}."', 'f"This computer: {facts.windows}.\\nNVDA: {facts.nvdaVersion}."', 2),
		("Lists the recent notifications from Windows and programs", "Lists the recent notifications from the desktop and programs"),
		("the version details of the program you are in, NVDA and Windows, to read", "the version details of the program you are in, NVDA and this computer's system, to read"),
		("the version details of the program you are in, NVDA and Windows to the clipboard", "the version details of the program you are in, NVDA and this computer's system to the clipboard"),
		('"No JAWS key map was found on this computer."', '"There is no JAWS key map here yet. Bring your JAWS settings over first, with the JAWS Migration Assistant."'),
		("its notification keys, N and Shift+N, D for audio ducking, F11", "its notification keys, N and Shift+N, F11"),
	],
	"gui/settingsPanel.py": [
		("in Alt+Tab or when you come to a list in &File Explorer", "when you come to a list in the &file manager"),
		("Keep the notifications Windows and programs send", "Keep the notifications the desktop and programs send"),
		("Say Edge and Chrome windows and pages as JAWS does", "Say Chrome, Chromium and Edge windows and pages as JAWS does"),
		("Keep the speech rate, pitch and volume you set, and audio ducking, the same", "Keep the speech rate, pitch and volume you set the same"),
		# Alt+O is GTK's own key for OK.
		("Say a control's type and state &once", "Say a control's type and state onc&e"),
		('"Say a system &tray icon when you move to it, not each time its program changes it"', '"Say a program\'s icon in MATE\'s panel when you move to i&t, not each time the program changes it"'),
	],
	"gui/wizard.py": [
		('Add-ons such as "\n\t\t\t"Custom Browse Mode turn on a profile', 'Some add-ons "\n\t\t\t"turn on a profile'),
		("Only the shared settings, which apply to everyone on this computer", "Only the shared settings, which apply to everyone who uses that Windows"),
		('"&Found on this computer:"', '"&Found in your JAWS settings:"'),
		# Alt+C is Cancel's key in every window of GTK.
		("use the JAWS &command instead", "use the JAWS comman&d instead"),
		('"&Copy every JAWS sound into ClassicSpeech"', '"Copy &all JAWS sounds into ClassicSpeech"'),
		('f"&Copy all {len(allSounds)} JAWS sounds', 'f"Copy &all {len(allSounds)} JAWS sounds'),
		('"nothing equivalent on this computer"', '"nothing equivalent in NVDA"'),
		('"Eloquence or IBM ViaVoice found: {len(eloquence)}, for example {eloquence[0]}."', '"Voices like JAWS\'s Eloquence: {len(eloquence)}, for example {eloquence[0]}."'),
		('"No Eloquence or IBM ViaVoice engine was found for NVDA."', '"NVDA has no voice like JAWS\'s Eloquence here."'),
		(
			'"Eloquence or IBM ViaVoice for NVDA: " + ("; ".join(eloquence[:4]) if eloquence else "none found. Install the IBMTTS add-on or an Eloquence SAPI 5 voice to keep Eloquence.")',
			'"In the place of Eloquence: " + ("; ".join(eloquence[:4]) if eloquence else "nothing. This NVDA was built without OpenEVV, its voice like Eloquence.")',
		),
	],
	"gui/importDialog.py": [
		('"No JAWS settings were found on this computer."', '"No JAWS settings have been brought here yet."'),
	],
	"jawsKeyMap.py": [
		("Show the version details of the active program, NVDA and Windows, to read", "Show the version details of the active program, NVDA and this computer's system, to read"),
		("Copy the version details of the active program, NVDA and Windows to the clipboard", "Copy the version details of the active program, NVDA and this computer's system to the clipboard"),
	],
	"keyPlan.py": [
		('"NVDA handles this Windows key itself"', '"NVDA handles this key itself"', 2),
		# The key goes by its name for the person here, as in Linda's Input gestures window.
		('prefix, _sep, main = str(gesture).partition(":")\n	layout = _identifierLayout(gesture)', 'prefix, _sep, main = str(gesture).replace("NVDA", "Linda").partition(":")\n	layout = _identifierLayout(gesture)'),
	],
	"managers.py": [
		('"Custom Browse Mode from the Add-on Store can switch NVDA profiles when browse mode is on."', '"The add-on Custom Browse Mode, which switches profiles for browse mode, is only for NVDA on Windows."'),
		('"Custom Labels from the Add-on Store lets you name unlabeled controls again in NVDA."', '"The add-on Custom Labels, which names controls, is only for NVDA on Windows."'),
		('Custom Notifications from the Add-on Store lets you choose how "', 'The add-on Custom Notifications, which changes how "'),
		('"they are read. Your notification history', '"they are read, is only for NVDA on Windows. Your notification history'),
		('"Custom Labels from the Add-on Store gives NVDA the same ability. Your prompts', '"NVDA has no such command, and the add-on Custom Labels is only for NVDA on Windows. Your prompts'),
		("Enhanced Control Support from the Add-on Store adds support for more controls. ", "The add-on Enhanced Control Support, which reads more kinds of controls, is only for NVDA on Windows. "),
		('look for an NVDA add-on that does the same."', 'look for an add-on for NVDA that does the same."'),
		("Adds NVDA support for controls it does not recognize on its own", "Reads controls that NVDA on Windows does not recognize on its own"),
		("Turns on an NVDA configuration profile whenever", "Turns on a configuration profile whenever"),
		("Chooses how NVDA reads Windows notifications:", "Chooses how NVDA on Windows reads notifications:"),
		("new to computers, Windows or NVDA, much like", "new to computers or to a screen reader, much like"),
	],
	"migrator.py": [
		('which is not installed. Install ClassicSpeech "\n', 'which is not installed. Get its package and "\n'),
		('"(https://github.com/joshknnd1982/classicspeech-nvda), restart NVDA, then try again.', '"choose Add ClassicSpeech to NVDA in the applications menu. Restart NVDA, then try again.'),
		("No JAWS settings were found on this computer, so there are", "No JAWS settings have been brought here yet, so there are"),
	],
	"quickSettings.py": [
		('NO_PROGRAM = "Windows"', 'NO_PROGRAM = "Linux"'),
	],
	"report.py": [
		("look for an NVDA add-on that does the same, or ask an NVDA add-on developer.", "look for an add-on for NVDA that does the same, or ask somebody who writes them."),
		('"standard Windows keys NVDA handles itself"', '"standard keys NVDA handles itself"'),
	],
	"safety.py": [
		(
			_UNINSTALL,
			'	"JAWS on your Windows computer was not changed: the assistant only read your JAWS settings, and works with a copy of them. "\n'
			'	"The copy is in NVDA\'s settings folder, in jawsMigrator, windows. "\n'
			'	"You can delete that folder when you are happy with the migration."\n',
		),
	],
	"settingsMap.py": [
		("ClassicSpeech: use the Windows date format: ", "ClassicSpeech: use the computer's language settings for date format: "),
	],
	"systemCheck.py": [
		('f"Windows: {facts.windows}, {facts.architecture}"', 'f"This computer: {facts.windows}, {facts.architecture}"'),
		('"JAWS is not installed on this computer", "No JAWS program, registry entries or settings folders were found."', '"There are no JAWS settings yet", "Go back one step and choose where they are."'),
		('f"{jaws.displayName} is installed in {jaws.installDir}"', 'f"{jaws.displayName}: its settings were copied here, and its program is on the Windows drive, in {jaws.installDir}"'),
		('f"JAWS {jaws.version} settings were found, but the JAWS program is not installed"', 'f"JAWS {jaws.version}: its settings were copied here from Windows"'),
		("f\"JAWS {jaws.version} has no personal settings for {facts.userName or 'this Windows user'}\"", 'f"JAWS {jaws.version} has no personal settings in what was copied"'),
		('"Only the shared settings, which apply to everyone on this computer, can be migrated."', '"Only the shared settings, which apply to everyone who uses that Windows, can be migrated."'),
		('"Windows denied access to a settings folder. Files', '"There is no permission to read a settings folder. Files'),
		("ClassicSpeech; the assistant offers to install its newest version.", "ClassicSpeech, a package of its own. The step about add-ons says how to add it."),
		('f"NVDA {facts.nvdaVersion} ({kind})"', 'f"NVDA {facts.nvdaVersion}"'),
	],
}

#: Texts that keep the name NVDA: those that name a key ("kb:NVDA+shift+j"), the name alone, which is how the code names
#: NVDA's own key (jawsKeyMap), and what the assistant calls itself on the internet.
KEPT = re.compile(r"^kb(\([a-z]+\))?:|^NVDA$|\(\+https://")
#: The name on its own, not in a longer word, and also behind a line break as it is written in the source. NVDA on Windows
#: stays NVDA.
_NAME = r"(?:(?<![A-Za-z0-9_])|(?<=\\n))NVDA\b(?! on Windows)"


def forLinda(text: str) -> str:
	"""The screen reader by its name, with the article that goes with it. NVDA on Windows stays NVDA."""
	text = re.sub(r"\b([Aa])n (&?)" + _NAME, r"\1 \2Linda", text)
	return re.sub(_NAME, "Linda", text)


def _notes(tree: ast.Module) -> list:
	"""The notes for people who read the source (docstrings, which nothing says)."""
	notes = []
	for node in ast.walk(tree):
		if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
			first = node.body[0]
			if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
				notes.append(first.value)
	return notes


def _texts(source: str):
	"""Every text in the source: ``(start, end, the text as it is written)``. The parts of an f-string count one by one."""
	if sys.version_info < (3, 12):
		sys.exit("Python 3.12 or later is needed: earlier ones don't tell the words of an f-string from the code in it.")
	notes = {(note.lineno, note.col_offset) for note in _notes(ast.parse(source))}
	for token in tokenize.generate_tokens(io.StringIO(source).readline):
		# A note stands at the start of its line, with only tabs before it.
		if token.type == tokenize.FSTRING_MIDDLE or (token.type == tokenize.STRING and token.start not in notes):
			yield token


def _inside(written: str) -> str:
	"""What stands between the quotes of a text."""
	return re.sub(r"^[a-zA-Z]*('''|\"\"\"|'|\")(.*)\1$", r"\2", written, flags=re.DOTALL)


def rename(source: str) -> str:
	"""``source`` with Linda in the place of NVDA in every text."""
	lines = source.splitlines(keepends=True)
	starts = [0]
	for line in lines:
		starts.append(starts[-1] + len(line))
	pieces, done = [], 0
	for token in _texts(source):
		begin = starts[token.start[0] - 1] + token.start[1]
		end = starts[token.end[0] - 1] + token.end[1]
		written = source[begin:end]
		if "NVDA" not in written or KEPT.search(_inside(written)):
			continue
		pieces += [source[done:begin], forLinda(written)]
		done = end
	return "".join([*pieces, source[done:]])


def change(name: str, source: str) -> str:
	"""The file ``name`` (from the assistant's folder, with ``/``) with its words for Linda."""
	for old, new, *times in PIECES.get(name, ()):
		expected = times[0] if times else 1
		found = source.count(old)
		if found != expected:
			sys.exit(f"{name} was expected to say this {expected} times, and says it {found} times: {old!r}")
		source = source.replace(old, new)
	source = rename(source)
	_check(name, source)
	return source


def _check(name: str, source: str) -> None:
	"""No text may be left that calls the screen reader NVDA."""
	tree = ast.parse(source, name)
	notes = {id(note) for note in _notes(tree)}
	for node in ast.walk(tree):
		if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in notes:
			if not KEPT.search(node.value) and re.search(r"\bNVDA\b(?! on Windows)", node.value):
				sys.exit(f"{name}, line {node.lineno}, still says NVDA: {node.value[:200]!r}")
