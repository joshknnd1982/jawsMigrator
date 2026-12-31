# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.

"""JAWS settings and commands whose NVDA equivalent only exists on Windows.

They are not set and not given a keystroke here. The report lists them with the reason, as it lists everything else that
could not move.
"""

from __future__ import annotations

DUCKING = "It lowers the sound of other programs, which Windows does for NVDA. Linda has no such setting."
OUTLOOK = "It is for Microsoft Outlook for Windows, which does not run here."


def settings(result) -> None:
	"""Take out of a settingsMap.MappingResult what Linda has no setting for."""
	from .. import outlookMessages, settingsMap

	reasons = {
		(settingsMap.NVDA, ("audio", "audioDuckingMode")): ("options", "LowerOtherAppsVolumeWhileJAWSIsRunning", DUCKING),
		(settingsMap.ASSISTANT, (outlookMessages.READ_KEY,)): ("NonJCFOptions", "MessageSayAllVerbosity", OUTLOOK),
	}
	for change in list(result.changes):
		found = reasons.get((change.target, tuple(change.path)))
		if found is not None:
			section, key, reason = found
			result.changes.remove(change)
			result.notMigrated.append(settingsMap.NotMigrated(section, key, str(int(bool(change.value))), reason))


def commands(scripts: dict) -> None:
	"""The same for jawsKeyMap.SCRIPT_MAP. Text recognition is Tesseract's here, in the place of the one in Windows."""
	scripts.pop("toggleaudioducking", None)
	for name, (module, className, script, _description) in list(scripts.items()):
		if script == "recognizeWithUwpOcr":
			scripts[name] = (module, className, "recognizeWithTesseractOcr", "Recognize the navigator object's content (the focus by default) with Tesseract OCR")


#: Why, for the report's list of JAWS commands without an equivalent.
COMMAND_REASONS = {"toggleaudioducking": DUCKING}
