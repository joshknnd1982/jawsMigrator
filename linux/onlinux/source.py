# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.

"""The copy of the JAWS settings in Linda's settings folder, in the place of %APPDATA% and %PROGRAMDATA%.

``jawsDetect`` asks here for the two folders Windows has, and for what was seen of the JAWS program on the
Windows drive. ``windowsFiles`` makes the copy.
"""

from __future__ import annotations

import os

from .. import nvdaEnv
from . import windowsFiles


def dataDir() -> str:
	return nvdaEnv.addonDataDir()


def appDataFolder() -> str:
	return os.path.join(windowsFiles.copyFolder(dataDir()), windowsFiles.APP_DATA)


def programDataFolder() -> str:
	return os.path.join(windowsFiles.copyFolder(dataDir()), windowsFiles.PROGRAM_DATA)


def record() -> dict:
	"""What the copy was made from; empty before the person chose a place."""
	return windowsFiles.readRecord(dataDir())


def hasSettings() -> bool:
	return windowsFiles.copyAsPlace(dataDir()) is not None


def describe() -> str:
	"""Where the settings came from, for the texts and the report; "" without a copy."""
	place = windowsFiles.copyAsPlace(dataDir())
	if place is None:
		return ""
	source = {
		windowsFiles.DRIVE: "the Windows drive",
		windowsFiles.FOLDER: "the folder",
		windowsFiles.ZIP: "the zip file",
	}.get(str(record().get("kind")), "")
	who = f", Windows user {place.user}" if place.user else ""
	return f"{source} {place.path}{who}, copied on {place.copied}".strip()


def skipped() -> list:
	"""The files that were not copied, each with the reason."""
	return [str(item) for item in record().get("skipped") or []]


def describePrograms(installations: list) -> None:
	"""Give each JAWS version what was seen of its program on the Windows drive (see jawsDetect.findJawsInstallations)."""
	programs = record().get("programs")
	if not isinstance(programs, dict):
		return
	for jaws in installations:
		program = programs.get(jaws.version)
		if isinstance(program, dict):
			jaws.installDir = str(program.get("folder") or "")
			jaws.productVersion = str(program.get("productVersion") or "")
			jaws.fileVersion = str(program.get("fileVersion") or "")
			jaws.programInstalled = bool(jaws.installDir)


def originals() -> list:
	"""The JAWS folders on the Windows drive or in the chosen folder. The assistant never writes there."""
	data = record()
	if data.get("kind") == windowsFiles.ZIP:
		return [str(data.get("path") or "")]
	roots = [root for versions in (data.get("originals") or {}).values() if isinstance(versions, dict) for root in versions.values()]
	roots.extend(program.get("folder") for program in (data.get("programs") or {}).values() if isinstance(program, dict))
	return [str(root) for root in roots if root]


def leaseyEvidence() -> list:
	return [str(item) for item in record().get("leasey") or []]
