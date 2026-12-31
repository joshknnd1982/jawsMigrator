# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.

"""The other add-ons the assistant speaks of, in Linda.

On Windows the assistant downloads them from GitHub and from NVDA's Add-on Store. Those downloads are for Windows.
ClassicSpeech has a package of its own for Linda, which brings a command that puts it there; the others have none. So
nothing is downloaded or installed here: the assistant says what there is and how to get it.
"""

from __future__ import annotations

from .. import addonUpdates, debugLog, managers, nvdaEnv, state

#: The command of ClassicSpeech's package, and its entry in the applications menu.
CLASSIC_SPEECH_COMMAND = "classicspeech-linda-setup"
CLASSIC_SPEECH_ENTRY = "Add ClassicSpeech to Linda"
#: The same of the assistant's own package.
OWN_ENTRY = "Add JAWS Migration Assistant to Linda"

INTRODUCTION = (
	"ClassicSpeech brings JAWS schemes, voice aliases and sounds to Linda. It is a package of its own, and the assistant "
	"does not install it for you. The box says whether you have it, how to add it, and which other add-ons there are only for "
	"NVDA on Windows."
)

HOW_TO_ADD = (
	f"ClassicSpeech for Linda is a package of its own. Get it from Sona Manager, or from its page, {addonUpdates.CLASSIC_SPEECH_PAGE}. "
	f'Then choose "{CLASSIC_SPEECH_ENTRY}" in the applications menu, or run this command: {CLASSIC_SPEECH_COMMAND}. '
	"Restart Linda after that, and open the JAWS Migration Assistant again to bring over what needs it."
)

EXPLANATION = (
	"ClassicSpeech is an add-on for speech and sound schemes, voice profiles and verbosity, much like JAWS's Speech and Sounds "
	"Manager and voice aliases. The JAWS Migration Assistant uses it for:\n"
	"- your JAWS speech and sound schemes, and the voices of your JAWS voice aliases;\n"
	"- JAWS sounds in place of Linda's own sounds, and every JAWS sound, ready to use;\n"
	"- JAWS verbosity, number and text settings.\n\n"
	"Without it, everything Linda itself supports is still migrated, and Linda keeps its own sounds.\n\n" + HOW_TO_ADD
)

UPDATE_BY_PACKAGE = (
	"On Linux a new version comes as a new package. Update the package the way you installed it. Then choose "
	f'"{OWN_ENTRY}" in the applications menu, and restart Linda. Your settings, backups and migration reports are kept.'
)

ONLY_WINDOWS = "It is for NVDA on Windows, so it can't be added to Linda."


def classicSpeechLine(info) -> str:
	if info.installed:
		return f"ClassicSpeech {info.version} is installed. A new version of it comes as a new package too: update that, then choose \"{CLASSIC_SPEECH_ENTRY}\" in the applications menu."
	return "ClassicSpeech is not installed. " + HOW_TO_ADD


def about(facts) -> str:
	"""The text of the step about add-ons."""
	parts = [
		f"{classicSpeechLine(facts.classicSpeech)}\nWhat it does: {addonUpdates.CLASSIC_SPEECH_ADDON.why}",
		*(f"{addon.name}: {ONLY_WINDOWS}\nWhat it does there: {addon.why}\nWithout it: {addon.ifNotInstalled}" for addon in managers.RECOMMENDED_ADDONS),
	]
	return "\n\n".join(parts)


def _offer(automatic: bool) -> bool:
	"""Say how to add ClassicSpeech. Whether not to say it again."""
	import gui
	import wx

	from ..gui import classicSpeechOffer
	from ..gui.common import postPopup, prePopup, speak

	prePopup()
	try:
		dialog = classicSpeechOffer.ClassicSpeechOfferDialog(
			gui.mainFrame, "ClassicSpeech is not in Linda yet.", "&About ClassicSpeech:", EXPLANATION, "Copy the co&mmand", automatic,
		)
		try:
			def copy(event):
				import api

				copied = api.copyToClip(CLASSIC_SPEECH_COMMAND)
				speak(f"Copied: {CLASSIC_SPEECH_COMMAND}" if copied else "The command could not be copied")

			dialog.installButton.Unbind(wx.EVT_BUTTON)
			dialog.installButton.Bind(wx.EVT_BUTTON, copy)
			dialog.laterButton.SetLabel("&Continue without it" if automatic else "&Close")
			dialog.laterButton.SetDefault()
			dialog.Layout()
			dialog.ShowModal()
			return dialog.dontOfferAgain
		finally:
			dialog.Destroy()
	finally:
		postPopup()


def offerClassicSpeech(automatic: bool) -> bool:
	"""In the place of classicSpeechOffer.offerInstall. Always False: nothing was installed, and the assistant goes on."""
	from ..gui import classicSpeechOffer

	if automatic and state.get(classicSpeechOffer.DECLINED_KEY):
		return False
	dontOffer = _offer(automatic)
	if dontOffer:
		state.set(classicSpeechOffer.DECLINED_KEY, True)
	debugLog.note(f"said how to add ClassicSpeech ({'automatic' if automatic else 'asked for'}){', not again' if dontOffer else ''}")
	return False


def installOrUpdateClassicSpeech() -> bool:
	"""In the place of classicSpeechOffer.installOrUpdate."""
	import wx

	from ..gui.common import TITLE, messageBox

	info = nvdaEnv.classicSpeechInfo()
	if not info.installed:
		return offerClassicSpeech(automatic=False)
	messageBox(classicSpeechLine(info), TITLE, wx.OK | wx.ICON_INFORMATION)
	return False


def report(builder, facts) -> None:
	"""The report's part about add-ons, and the parts of the assistant that are not here."""
	from . import leftOff

	builder.heading(2, "Add-ons")
	builder.paragraph(classicSpeechLine(facts.classicSpeech))
	for addon in managers.RECOMMENDED_ADDONS:
		builder.paragraph(f"{addon.name}: {addon.why} {ONLY_WINDOWS} {addon.ifNotInstalled}")
	builder.heading(2, "What the assistant does only on Windows")
	builder.items(leftOff.asText())
