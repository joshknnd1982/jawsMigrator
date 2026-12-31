# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.

"""JAWS's voices as the voices Linda has.

OpenEVV is Linda's voice of Eloquence's kind: it has Eloquence's eight persons in each language and Eloquence's own speeds,
so a JAWS profile for Eloquence carries over as it does to an Eloquence add-on in NVDA. A voice of it is a language and a
person in one ("65536:1" is Reed in American English), where the drivers for Windows have the two apart.

The other JAWS synthesizers have no engine of their own on Linux. For them the assistant offers the synthesizers Linda has,
the one that speaks now first.

``addTo`` gives this to the ``voices`` module as it is loaded, in one place.
"""

from __future__ import annotations

import dataclasses
import functools
import re

DRIVER = "openevv"
#: MIN_RATE and MAX_RATE of synthDrivers/openevv.py: Eloquence's own speeds for its 0 and 100 percent.
RATE_RANGE = (40, 156)
#: A voice of OpenEVV: the person's number, with the language's number before it where the engine has several languages.
_VOICE = re.compile(r"^(?:(?P<language>\d+):)?(?P<person>[1-8])$")
#: Never offered as a stand-in: no speech, and the driver that chooses another one.
_NO_STAND_INS = {"silence", "auto"}


def isOpenEvv(voices: dict) -> bool:
	"""Whether ``{voice id: (name, language)}`` are OpenEVV's."""
	return bool(voices) and all(_VOICE.match(str(voiceId)) for voiceId in voices)


def _sameLanguage(first, second) -> int:
	"""2 for the same language and country, 1 for the same language, 0 for another one."""
	a, b = (str(value or "").lower().replace("-", "_") for value in (first, second))
	if not a or not b:
		return 0
	return 2 if a == b else int(a.split("_", 1)[0] == b.split("_", 1)[0])


def personVoice(voices: dict, person: str, languageCode: str | None = None, currentVoice=None) -> str | None:
	"""OpenEVV's voice for a JAWS Eloquence person, in the language asked for, or in the one of ``currentVoice``."""
	from .. import voices as jawsVoices

	wanted = (person or "").strip().lower()
	if not wanted or not isOpenEvv(voices):
		return None
	language = languageCode or (voices.get(str(currentVoice)) or (None, None))[1]
	number = jawsVoices.ELOQUENCE_VARIANTS.get(wanted)
	names = (wanted, *jawsVoices.PERSON_SYNONYMS.get(wanted, ()))
	best, bestScore = None, -1
	for voiceId, (name, itsLanguage) in voices.items():
		# "US English - Reed": the person is what comes after the language.
		itsPerson = str(name).rpartition(" - ")[2].strip().lower()
		if itsPerson not in names and _VOICE.match(str(voiceId)).group("person") != number:
			continue
		score = 2 * _sameLanguage(itsLanguage, language) + (itsPerson in names)
		if score > bestScore:
			best, bestScore = voiceId, score
	return best


def _currentSynth() -> str:
	try:
		import synthDriverHandler

		synth = synthDriverHandler.getSynth()
		return synth.name if synth is not None else ""
	except Exception:
		return ""


def standIns(label: str, synths: list, option) -> list:
	"""Linda's synthesizers for a JAWS synthesizer that has none of its own here, the one that speaks now first."""
	current = _currentSynth().lower()
	ordered = sorted((name.lower() != current, name.lower() != DRIVER, index) for index, (name, _description) in enumerate(synths))
	result = []
	for rank, (isOther, _isNotEvv, index) in enumerate(ordered):
		name, description = synths[index]
		if name.lower() not in _NO_STAND_INS:
			reason = f"{label} does not exist on Linux; this is " + ("the synthesizer in use now" if not isOther else "another synthesizer Linda has")
			result.append(option(name, description, reason=reason, score=20 - rank))
	return result


def addTo(voices) -> None:
	"""Teach the ``voices`` module Linda's synthesizers."""
	voices._ELOQUENCE_WORDS = (*voices._ELOQUENCE_WORDS, DRIVER)
	eloquence = voices.JAWS_SYNTHS["eloq"]
	voices.JAWS_SYNTHS["eloq"] = dataclasses.replace(
		eloquence, nvdaDrivers=(DRIVER, *eloquence.nvdaDrivers), nvdaDriverWords=(*eloquence.nvdaDriverWords, DRIVER),
	)
	voices.ECI_RATE_RANGES[DRIVER] = RATE_RANGE

	matchVoice, findNvdaEquivalents = voices.matchVoice, voices.findNvdaEquivalents

	@functools.wraps(matchVoice)
	def matchHere(available, jawsVoiceName, languageCode):
		return personVoice(available, jawsVoiceName, languageCode) or matchVoice(available, jawsVoiceName, languageCode)

	@functools.wraps(findNvdaEquivalents)
	def findHere(jawsSynthName, jawsVoiceName, nvdaSynths, sapiVoices, oneCoreVoices, languageCode=None, limit=10):
		found = findNvdaEquivalents(jawsSynthName, jawsVoiceName, nvdaSynths, sapiVoices, oneCoreVoices, languageCode, limit)
		return found or standIns(voices.synthInfo(jawsSynthName).label, nvdaSynths, voices.NvdaVoiceOption)[:limit]

	voices.matchVoice, voices.findNvdaEquivalents = matchHere, findHere
