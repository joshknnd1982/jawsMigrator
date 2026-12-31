# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.
"""The settings of a JAWS that never was: made-up files in JAWS's formats, for the tests. Nothing in them is from JAWS.

	python3 madeUpJaws.py drive FOLDER     a Windows drive, with the folders and letters' cases Windows has
	python3 madeUpJaws.py copy FOLDER      what the guide says to copy: AppData and ProgramData, each with Freedom Scientific
	python3 madeUpJaws.py zip FILE         the same as a zip file, made as Windows makes it
"""

import io
import math
import os
import struct
import sys
import wave
import zipfile

VERSION = "2026"
USER = "Ann"
#: The words the tests listen for.
WORD, SAID_AS = "sonaria", "so nah ree ah"
FIREFOX_WORD, FIREFOX_SAID_AS = "zebrina", "zeh bree nah"
NUMBER_SIGN = "hash mark"


def tone(hz: float, seconds: float = 0.08) -> bytes:
	stream = io.BytesIO()
	with wave.open(stream, "wb") as sound:
		sound.setnchannels(1)
		sound.setsampwidth(2)
		sound.setframerate(22050)
		sound.writeframes(b"".join(struct.pack("<h", int(6000 * math.sin(2 * math.pi * hz * n / 22050))) for n in range(int(22050 * seconds))))
	return stream.getvalue()


SHARED = {
	"Settings/enu/Default.JCF": """; made up for a test
[options]
TypingEcho=1
TypingInterrupt=1
ScreenEcho=1
KeyboardType=Desktop
JAWSInsertKey=3
Verbosity=0
Synthesizer=Synth1
Scheme=Made Up
SpeechHistory=1
ProgressBarUpdateInterval=1
[Voice Profiles]
ActiveVoiceProfileName=Eloquence
[OutputModes]
ACCESS_KEY=1|1|0|Access Key
TOOL_TIP=1|0|0|Tool Tip
JAWS_MESSAGE=1|1|0|JAWS Message
[HTML]
DocumentPresentationMode=0
[VirtualCursorVerbosity]
VirtualCursorVerbosityLevel=1
List=1|1|0
[NonJCFOptions]
TblHeaders=1
SayAllOnDocumentLoad=1
[FormsMode]
AutoFormsMode=1
EnterFormsModeSound=form.wav
""",
	"Settings/enu/jfw.ini": """[Synthesizers]
Synth1Name=eloq
Synth1LongName=Eloquence Software
Synth1Driver=eloq
Synth2Name=dtsoft
Synth2LongName=DECtalk Software
Synth2Driver=dtsoft
""",
	"Settings/enu/ConfigNames.ini": "[ConfigNames]\nfirefox=Firefox\nchrome=Chrome\nshell32=Explorer Parts\n",
	"Settings/enu/default.jkm": """[Keyboard Layouts]
Laptop=Common
[Common Keys]
JAWSKey+T=SayWindowTitle
JAWSKey+F12=SaySystemTime
JAWSKey+DownArrow=SayAll
JAWSKey+F7=SelectALink
JAWSKey+F6=SelectAHeading
JAWSKey+Space&H=ShowSpeechHistory
JAWSKey+V=QuickSettings
JAWSKey+Control+V=SayAppVersion
JAWSKey+Shift+B=SayBatteryLevel
[Desktop Keys]
JAWSKey+PageDown=SayBottomLineOfWindow
[Laptop Keys]
CapsLock+PageDown=SayBottomLineOfWindow
[Quick Navigation Keys]
h=MoveToNextHeading
shift+h=MoveToPriorHeading
r=MoveToNextRegion
shift+r=MoveToPriorRegion
a=MoveToNextRadioButton
shift+a=MoveToPriorRadioButton
""",
	"Settings/enu/Default.JDF": ".quillon.kwee yon.*.*.*.0.0.\n.brindle.brin dull.*.Eloquence Software.*.0.0.\n",
	"Settings/enu/Firefox.jdf": f".{FIREFOX_WORD}.{FIREFOX_SAID_AS}.*.*.*.0.0.\n",
	"Settings/enu/eloq.sbl": "[0x409]\nsymbol1=! 11000000 exclaim!\nsymbol2=# 11111101 number\nsymbol3=& 11111100 and\n",
	"Settings/enu/Made Up.smf": """[Information]
Title=Made Up
[ControlType Behavior Table]
47=3|NormalVoice||LinkVoice|
68=2|NormalVoice|heading.wav||
[Attribute Behavior Table]
default=0
0X3=1|BoldVoice|||
[Font Name Behavior Table]
default=0
[Font Size Behavior Table]
default=0
[Color Behavior Table]
default=0
""",
	"Settings/enu/Sounds/form.wav": tone(660),
	"Settings/enu/Sounds/heading.wav": tone(880),
	"Settings/enu/Sounds/boink1.wav": tone(440),
	"Settings/enu/Sounds/BlindsDownOnly.wav": tone(330),
	"Settings/enu/Sounds/BlindsUpOnly.wav": tone(550),
	"Settings/VoiceProfiles/Eloquence.vpf": """[Options]
PrimarySynthesizer=eloq
[enu-Global]
Rate=57
Pitch=65
Volume=100
Punctuation=2
SynthLang=American English
SynthLangID=0x409
VoiceName=Reed
Parent=None
[enu-JAWSCursor]
Pitch=58
VoiceName=Glen
Parent=Global
[enu-Message]
VoiceName=Rocko
Parent=Global
[enu-Voice Aliases]
LinkVoice=Shelly
BoldVoice=Glen|0|0
HeadingLevel2Voice=Rocko|10%|0
""",
	"Settings/VoiceProfiles/DECtalk.vpf": "[Options]\nPrimarySynthesizer=dtsoft\n[enu-Global]\nRate=250\nPitch=50\nVoiceName=Paul\nParent=None\n",
	"Scripts/enu/Default.jss": 'Script MadeUp ()\nSayString ("made up")\nEndScript\n',
	# What JAWS has in other languages stays out.
	"Settings/deu/Default.jcf": "[options]\nTypingEcho=0\n",
}
USERS = {
	"Settings/enu/DEFAULT.JCF": """[Options]
TypingEcho=2
Indentation=1
PhoneticCharAfterPause=1
MouseSpeechEnabled=0
LowerOtherAppsVolumeWhileJAWSIsRunning=1
SmartNavigation=2
[VirtualCursorVerbosity]
BlockQuotation=0|0|0
""",
	"Settings/enu/Firefox.jcf": "[options]\nTypingEcho=0\nIndentation=0\n",
	"Settings/enu/Explorer Parts.jcf": "[options]\nTypingEcho=1\n",
	"Settings/enu/Default.jdf": f".{WORD}.{SAID_AS}.*.*.*.0.0.\n",
	"Settings/enu/eloq.sbl": f"[0x409]\nsymbol1=! 11000000 exclaim!\nsymbol2=# 11111101 {NUMBER_SIGN}\n",
	"Settings/enu/Default.JKM": "[Common Keys]\nControl+Shift+K=SayWindowTitle\nJAWSKey+Shift+F12=SaySystemTime\nControl+Shift+F9=SaySystemTime\nControl+Shift+J=MyOwnScript\n",
	"Settings/enu/Default.jss": 'Include "hjconst.jsh"\nScript MyOwnScript ()\nSayString ("mine")\nEndScript\n',
	"Settings/VoiceProfiles/Eloquence.VPF": "[ENU-Global]\nRate=95\nVoiceName=Shelly\n",
	"Transient-Session/enu/passing.txt": "not a setting\n",
}


def _bytes(content) -> bytes:
	return content if isinstance(content, bytes) else content.replace("\n", "\r\n").encode("cp1252")


def program(product: str = "2026.2605.42.400") -> bytes:
	"""A file that says its version as a Windows program does, and does nothing."""

	def text(value):
		return value.encode("utf-16-le") + b"\0\0"

	def padded(data):
		return data + b"\0" * (-len(data) % 4)

	def entry(name, value):
		body = padded(b"\0" * 6 + text(name))[6:] + text(value)
		return padded(struct.pack("<HHH", len(body) + 6, len(value) + 1, 1) + body)

	strings = entry("FileVersion", product) + entry("ProductVersion", product)
	return b"MZ" + b"\x90" * 200 + padded(b"\0" * 6 + text("VS_VERSION_INFO")) + b"\0" * 52 + strings


def files(kind: str) -> dict:
	"""``{path with /: bytes}`` of a "drive" or a "copy"."""
	user, shared = {
		"drive": (f"Users/{USER}/AppData/Roaming", "ProgramData"),
		"copy": ("AppData", "ProgramData"),
	}[kind]
	result = {}
	for top, contents in ((user, USERS), (shared, SHARED)):
		for name, content in contents.items():
			result[f"{top}/Freedom Scientific/JAWS/{VERSION}/{name}"] = _bytes(content)
	if kind == "drive":
		result["Windows/System32/kernel32.dll"] = b"MZ made up"
		result["Users/Public/Documents/nothing.txt"] = b"nothing\r\n"
		result["Users/Bob/AppData/Roaming/Something/else.txt"] = b"else\r\n"
		result[f"Program Files/Freedom Scientific/JAWS/{VERSION}/jfw.exe"] = program()
	return result


def write(kind: str, folder: str) -> None:
	for name, content in files(kind).items():
		path = os.path.join(folder, *name.split("/"))
		os.makedirs(os.path.dirname(path), exist_ok=True)
		with open(path, "wb") as stream:
			stream.write(content)


def writeZip(path: str) -> None:
	with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
		for name, content in files("copy").items():
			archive.writestr("My JAWS/" + name, content)


if __name__ == "__main__":
	kind, target = sys.argv[1:]
	writeZip(target) if kind == "zip" else write(kind, target)
