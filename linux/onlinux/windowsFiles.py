# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.

"""Where the JAWS settings come from on Linux: the person's Windows, not this computer.

There is no JAWS for Linux, so there is no registry and no %APPDATA% to look in. The first step of the
assistant finds the settings in one of these places:

- a Windows drive that is open on this computer (``driveFolders``): each Windows user's
  ``Users/*/AppData/Roaming/Freedom Scientific/JAWS``, the shared ``ProgramData/Freedom
  Scientific/JAWS``, and the program's own folder, for its exact version;
- a folder, or a zip file, that the person copied from Windows and chose in a dialog.

What is chosen is copied (``copy``) into ``jawsMigrator/windows`` in Linda's settings folder, under
the names Windows gives those folders, and everything else in the assistant reads that copy. So the
settings are still there for the JAWS keystroke helper, QuickSettings and the next migration when the
drive is no longer connected. The Windows drive, the folder and the zip file are only ever opened for
reading.

Windows does not tell capital from small letters in file names, and Linux does. Every name is looked
up without regard to case, and the copy spells the names the assistant asks for as it asks for them.

Nothing in this module needs Linda or wxPython.
"""

from __future__ import annotations

import datetime
import json
import os
import re
import shutil
import time
import zipfile
from dataclasses import dataclass, field

#: The folder of the copy, in the assistant's own folder in Linda's settings folder.
COPY_FOLDER = "windows"
#: What the copy was made from, and what was seen of the JAWS program there.
RECORD = "from.json"
RECORD_VERSION = 1

DRIVE = "drive"
FOLDER = "folder"
ZIP = "zip"
COPY = "copy"

APP_DATA = "AppData"
PROGRAM_DATA = "ProgramData"
JAWS_PATH = ("Freedom Scientific", "JAWS")
JAWS_EXE = "jfw.exe"
VERSION = re.compile(r"^\d+(\.\d+)?$")

#: Folders JAWS fills with passing data while it runs; the assistant never reads them.
SKIPPED_FOLDERS = {"transient-focus", "transient-session"}
#: A settings file is never this large; a file that is belongs to something else.
MAX_FILE_BYTES = 200 * 1024 * 1024
MAX_FILES = 60000
#: How far a chosen folder or zip file is searched for JAWS's folders.
MAX_DEPTH = 12
MAX_SEARCHED_FOLDERS = 40000
#: Kept free on the disk when the copy is made.
SPACE_MARGIN = 100 * 1024 * 1024

#: Names the assistant asks for with these capitals, in a folder of JAWS settings.
FILE_NAMES = {
	name.lower(): name
	for name in ("Default.jkm", "Default.jcf", "default.jsd", "ConfigNames.ini", "jfw.ini", "Default.jdf", "default.sbl")
}
#: Folders beside those of the Windows users which belong to none of them.
NO_USERS = {"all users", "default", "default user", "public"}
#: Folders in a language folder (``Settings/enu``) the assistant asks for by name.
FOLDER_NAMES = {"sounds": "Sounds", "voiceprofiles": "VoiceProfiles"}

#: File systems Windows drives have, for the drives mounted somewhere else than where a desktop puts them.
WINDOWS_FILE_SYSTEMS = {"ntfs", "ntfs3", "fuseblk", "fuse.ntfs", "fuse.ntfs-3g", "ntfs-3g", "exfat", "fuse.exfat", "vfat", "msdos", "fuse.dislocker"}
#: Where desktops mount drives, and where people do it by hand: every folder in these is looked at.
MOUNT_PARENTS = ("/run/media", "/media", "/mnt")


class SourceError(Exception):
	"""The place can't be used; the message is for the person."""


# -- folders and zip files, read the same way ------------------------------------------------------


class FolderTree:
	"""A folder on the disk. Paths are tuples of names below it. Links are not followed, and nothing is written."""

	def __init__(self, root: str):
		self.root = root

	def full(self, path: tuple) -> str:
		return os.path.join(self.root, *path)

	def listing(self, path: tuple) -> tuple[list, list]:
		"""``(folders, files)`` in ``path``, sorted; both empty for one that can't be read."""
		folders, files = [], []
		try:
			with os.scandir(self.full(path)) as entries:
				for entry in entries:
					try:
						if entry.is_dir(follow_symlinks=False):
							folders.append(entry.name)
						elif entry.is_file(follow_symlinks=False):
							files.append(entry.name)
					except OSError:
						continue
		except OSError:
			pass
		return sorted(folders), sorted(files)

	def size(self, path: tuple) -> int:
		return os.stat(self.full(path), follow_symlinks=False).st_size

	def time(self, path: tuple) -> float:
		return os.stat(self.full(path), follow_symlinks=False).st_mtime

	def open(self, path: tuple):
		return open(self.full(path), "rb")

	def close(self) -> None:
		pass


class ZipTree:
	"""A zip file made on Windows, read without unpacking it."""

	def __init__(self, path: str):
		self.root = path
		try:
			self._zip = zipfile.ZipFile(path)
		except (OSError, zipfile.BadZipFile) as error:
			raise SourceError(f"{os.path.basename(path)} could not be opened as a zip file: {error}") from error
		self._folders: dict = {(): (set(), set())}
		self._members: dict = {}
		for member in self._zip.infolist():
			# Some Windows programs write the folders with backslashes.
			parts = tuple(part for part in member.filename.replace("\\", "/").split("/") if part not in ("", "."))
			if not parts or ".." in parts:
				continue
			isFolder = member.is_dir() or member.filename.endswith("\\")
			for depth in range(len(parts) if isFolder else len(parts) - 1):
				self._folders.setdefault(parts[:depth], (set(), set()))[0].add(parts[depth])
				self._folders.setdefault(parts[: depth + 1], (set(), set()))
			if not isFolder:
				self._folders.setdefault(parts[:-1], (set(), set()))[1].add(parts[-1])
				self._members[parts] = member

	def listing(self, path: tuple) -> tuple[list, list]:
		folders, files = self._folders.get(tuple(path), ((), ()))
		return sorted(folders), sorted(files)

	def size(self, path: tuple) -> int:
		return self._members[tuple(path)].file_size

	def time(self, path: tuple) -> float:
		try:
			return time.mktime((*self._members[tuple(path)].date_time, 0, 0, -1))
		except (ValueError, OverflowError):
			return time.time()

	def open(self, path: tuple):
		member = self._members[tuple(path)]
		if member.flag_bits & 0x1:
			raise SourceError("The zip file is protected with a password. Make one without a password.")
		return self._zip.open(member)

	def close(self) -> None:
		self._zip.close()


def _child(tree, path: tuple, name: str) -> tuple | None:
	"""The folder ``name`` in ``path``, whatever its capitals, or None."""
	folders, _files = tree.listing(path)
	if name in folders:
		return (*path, name)
	for folder in folders:
		if folder.lower() == name.lower():
			return (*path, folder)
	return None


def _below(tree, path: tuple, *names: str) -> tuple | None:
	for name in names:
		found = _child(tree, path, name)
		if found is None:
			return None
		path = found
	return path


def _file(tree, path: tuple, name: str) -> tuple | None:
	_folders, files = tree.listing(path)
	return next(((*path, file) for file in files if file.lower() == name.lower()), None)


# -- what is there -----------------------------------------------------------------------------------


@dataclass
class JawsProgram:
	"""The JAWS program in the program folder of a Windows drive."""

	folder: str
	productVersion: str = ""
	fileVersion: str = ""


@dataclass
class Place:
	"""JAWS settings of one Windows user, with the ones everyone on that computer shares."""

	kind: str
	#: The drive's folder, the folder or the zip file.
	path: str
	#: The drive's name, for a drive.
	name: str = ""
	#: The Windows user, "" when the folders don't say.
	user: str = ""
	#: ``{version: path in the tree}`` of the person's own and of the shared settings.
	userRoots: dict = field(default_factory=dict)
	sharedRoots: dict = field(default_factory=dict)
	#: ``{version: JawsProgram}``
	programs: dict = field(default_factory=dict)
	#: Folders of Hartgen Consultancy's Leasey seen there.
	leasey: list = field(default_factory=list)
	#: When the copy was made, for the copy in Linda's settings folder.
	copied: str = ""

	@property
	def versions(self) -> list:
		return sorted({*self.userRoots, *self.sharedRoots}, key=versionKey, reverse=True)

	def describe(self) -> str:
		"""One line for the list in the first step, the most telling words first."""
		versions = ", ".join(self.versions)
		who = f"Windows user {self.user}" if self.user else ("your own settings" if self.userRoots else "shared settings only")
		if self.user and not self.userRoots:
			who += ", shared settings only"
		where = {
			DRIVE: f"Windows drive {self.name or self.path}",
			FOLDER: f"folder {self.path}",
			ZIP: f"zip file {self.path}",
			COPY: f"the copy made on {self.copied} from {self.path}",
		}.get(self.kind, self.path)
		return f"JAWS {versions}, {who}, {where}"


def versionKey(version: str) -> tuple:
	"""JAWS 2026 is newer than JAWS 18.0, which came out in 2017."""
	match = re.match(r"(\d+)(?:\.(\d+))?", version or "")
	if not match:
		return (0, 0)
	major = int(match.group(1))
	return (major if major >= 1000 else major + 1999, int(match.group(2) or 0))


def _holdsSettings(tree, path: tuple) -> bool:
	"""Whether a version folder has JAWS settings or scripts in it."""
	return any(_child(tree, path, name) is not None for name in ("Settings", "Scripts"))


def _versionsIn(tree, path: tuple | None) -> dict:
	"""``{version: path}`` of the JAWS versions with settings in a folder named JAWS."""
	if path is None:
		return {}
	folders, _files = tree.listing(path)
	return {name: (*path, name) for name in folders if VERSION.match(name) and _holdsSettings(tree, (*path, name))}


def _programs(tree) -> dict:
	"""The JAWS programs in a drive's program folders."""
	found = {}
	folders, _files = tree.listing(())
	for folder in folders:
		if not folder.lower().startswith("program files"):
			continue
		jaws = _below(tree, (folder,), *JAWS_PATH)
		if jaws is None:
			continue
		for version in tree.listing(jaws)[0]:
			exe = _file(tree, (*jaws, version), JAWS_EXE) if VERSION.match(version) else None
			if exe is None or version in found:
				continue
			info = {}
			try:
				with tree.open(exe) as stream:
					info = programVersion(stream.read(MAX_FILE_BYTES))
			except (OSError, SourceError, zipfile.BadZipFile):
				pass
			found[version] = JawsProgram("/".join((tree.root, *jaws, version)), info.get("ProductVersion", ""), info.get("FileVersion", ""))
	return found


def _leasey(tree, *parents) -> list:
	found = []
	for parent in parents:
		if parent is None:
			continue
		for name in ("Hartgen Consultancy", "Leasey"):
			folder = _child(tree, parent, name)
			if folder is not None:
				found.append("Folder: " + "/".join((tree.root, *folder)))
	return found


def _windowsPlaces(tree, kind: str, name: str = "") -> list:
	"""The places in a tree with Windows's own folders at its top: a drive, or a copy of the whole ``Users`` folder."""
	users = {}
	leasey = {}
	for top, inside in (("Users", ("AppData", "Roaming")), ("Documents and Settings", ("Application Data",))):
		folder = _child(tree, (), top)
		if folder is None:
			continue
		for user in tree.listing(folder)[0]:
			if user.lower() in NO_USERS:
				continue
			roaming = _below(tree, (*folder, user), *inside)
			versions = _versionsIn(tree, _below(tree, roaming, *JAWS_PATH)) if roaming else {}
			if versions:
				users[user] = versions
				leasey[user] = _leasey(tree, roaming, _below(tree, (*folder, user), "AppData", "Local"))
	shared = {}
	programData = _child(tree, (), "ProgramData") or _below(tree, (), "Documents and Settings", "All Users", "Application Data")
	if programData is not None:
		shared = _versionsIn(tree, _below(tree, programData, *JAWS_PATH))
	if not users and not shared:
		return []
	programs = _programs(tree)
	common = _leasey(tree, programData, *[(folder,) for folder in tree.listing(())[0] if folder.lower().startswith("program files")])
	if not users:
		return [Place(kind, tree.root, name, "", {}, shared, programs, common)]
	return [Place(kind, tree.root, name, user, versions, dict(shared), dict(programs), leasey[user] + common) for user, versions in users.items()]


def _isShared(tree, path: tuple, outside: tuple) -> bool:
	"""Whether a version folder found in a chosen folder or zip file holds the shared settings, or one person's."""
	for name in reversed((*outside, *path)):
		if name.lower() in ("programdata", "all users"):
			return True
		if name.lower() in ("roaming", "appdata"):
			return False
	# Both folders are called Freedom Scientific in Windows, so a copy may not say which it is. JAWS keeps its own scripts
	# in the shared one only.
	return _child(tree, path, "Scripts") is not None


def _userOf(path: tuple, outside: tuple) -> str:
	names = (*outside, *path)
	lowered = [name.lower() for name in names]
	for index in reversed(range(len(names) - 1)):
		if lowered[index] in ("users", "documents and settings") and lowered[index + 1] not in NO_USERS:
			return names[index + 1]
	return ""


def _searched(tree, kind: str) -> list:
	"""Every version folder with JAWS settings anywhere in a chosen folder or zip file, as places."""
	outside: tuple = ()
	if kind == FOLDER:
		outside = tuple(part for part in os.path.abspath(tree.root).replace("\\", "/").split("/") if part)
		# The folders around the chosen one say whose settings these are only when one of JAWS's own folders was chosen.
		if not outside or not (outside[-1].lower() in ("freedom scientific", "jaws") or VERSION.match(outside[-1])):
			outside = ()
	users: dict = {}
	shared: dict = {}
	queue = [()]
	searched = 0
	while queue and searched < MAX_SEARCHED_FOLDERS:
		path = queue.pop(0)
		searched += 1
		name = path[-1] if path else (outside[-1] if outside else "")
		if VERSION.match(name) and _holdsSettings(tree, path):
			if _isShared(tree, path, outside):
				shared.setdefault(name, path)
			else:
				users.setdefault(_userOf(path, outside), {}).setdefault(name, path)
			continue
		if len(path) < MAX_DEPTH:
			queue.extend((*path, folder) for folder in tree.listing(path)[0] if folder.lower() not in SKIPPED_FOLDERS)
	if not users:
		return [Place(kind, tree.root, "", "", {}, shared)] if shared else []
	return [Place(kind, tree.root, "", user, versions, dict(shared)) for user, versions in sorted(users.items())]


def _versionFolderAbove(folder: str) -> str:
	"""``folder``, or the version folder it is in (``JAWS/2026``) when it is inside one: ``Settings``, ``enu``..."""
	path = os.path.abspath(folder)
	for _step in range(4):
		parent, name = os.path.split(path)
		if VERSION.match(name) and _holdsSettings(FolderTree(path), ()):
			return path
		if parent == path:
			break
		path = parent
	return folder


def _chosen(tree, kind: str) -> list:
	"""The places in a chosen folder or zip file: a whole Windows drive's folders, or JAWS's folders alone."""
	places = _windowsPlaces(tree, kind)
	return places if any(place.userRoots for place in places) else _searched(tree, kind)


def openTree(kind: str, path: str):
	return ZipTree(path) if kind == ZIP else FolderTree(path)


def placesInFolder(folder: str) -> list:
	"""The JAWS settings in a folder the person chose. Raises SourceError, saying what is wrong."""
	if not os.path.isdir(folder):
		raise SourceError(f"{folder} is not a folder that can be opened.")
	folder = _versionFolderAbove(folder)
	tree = FolderTree(folder)
	places = _chosen(tree, FOLDER)
	if not places:
		raise SourceError(f"There are no JAWS settings in {folder}. {WHAT_TO_CHOOSE}")
	return places


def placesInZip(path: str) -> list:
	"""The JAWS settings in a zip file the person chose. Raises SourceError, saying what is wrong."""
	tree = ZipTree(path)
	try:
		places = _chosen(tree, ZIP)
	finally:
		tree.close()
	if not places:
		raise SourceError(f"There are no JAWS settings in {path}. {WHAT_TO_CHOOSE}")
	return places


WHAT_TO_CHOOSE = (
	"JAWS keeps them in folders called Freedom Scientific, JAWS and then the version, such as 2026: your own ones in your "
	"Windows user's AppData, Roaming folder, and the shared ones in the ProgramData folder of the Windows drive. Choose a "
	"folder or zip file that has the folder Freedom Scientific in it."
)


# -- drives ------------------------------------------------------------------------------------------


def _mounts(path: str = "/proc/self/mountinfo") -> list:
	"""``(folder, file system)`` for every mounted file system."""
	result = []
	try:
		with open(path, encoding="utf-8", errors="surrogateescape") as stream:
			lines = stream.read().splitlines()
	except OSError:
		return result
	for line in lines:
		left, separator, right = line.partition(" - ")
		fields = left.split()
		if not separator or len(fields) < 5:
			continue
		folder = re.sub(r"\\([0-7]{3})", lambda match: chr(int(match.group(1), 8)), fields[4])
		result.append((folder, (right.split() or [""])[0]))
	return result


def driveFolders(parents: tuple = MOUNT_PARENTS, mounts: list | None = None) -> list:
	"""Folders where a Windows drive may be open: every mounted file system Windows uses, and each folder in the
	places desktops and people mount drives in."""
	found = []

	def add(folder: str):
		if folder not in found and folder != "/" and os.path.isdir(folder):
			found.append(folder)

	for folder, kind in _mounts() if mounts is None else mounts:
		if kind.lower() in WINDOWS_FILE_SYSTEMS:
			add(folder)
	for parent in parents:
		add(parent)
		for name in FolderTree(parent).listing(())[0]:
			add(os.path.join(parent, name))
			# /run/media and /media have a folder for each Linux user first.
			for inner in FolderTree(os.path.join(parent, name)).listing(())[0] if parent != "/mnt" else ():
				add(os.path.join(parent, name, inner))
	return found


def _looksLikeWindows(tree) -> bool:
	folders = {folder.lower() for folder in tree.listing(())[0]}
	return "programdata" in folders or "windows" in folders and "users" in folders


def drives(folders: list | None = None) -> list:
	"""``(folder, places)`` for every Windows drive that is open; no places for one without JAWS settings."""
	result = []
	for folder in driveFolders() if folders is None else folders:
		tree = FolderTree(folder)
		if not _looksLikeWindows(tree) or any(os.path.samefile(folder, other) for other, _places in result):
			continue
		result.append((folder, _windowsPlaces(tree, DRIVE, os.path.basename(folder.rstrip("/")) or folder)))
	return result


# -- the copy in Linda's settings folder ----------------------------------------------------------------


def copyFolder(dataDir: str) -> str:
	return os.path.join(dataDir, COPY_FOLDER)


def readRecord(dataDir: str) -> dict:
	"""What the copy was made from; empty without a copy."""
	try:
		with open(os.path.join(copyFolder(dataDir), RECORD), encoding="utf-8") as stream:
			record = json.load(stream)
	except (OSError, ValueError):
		return {}
	return record if isinstance(record, dict) else {}


def copyAsPlace(dataDir: str) -> Place | None:
	"""The copy made earlier, as a place to choose again, or None."""
	record = readRecord(dataDir)
	tree = FolderTree(copyFolder(dataDir))
	users = _versionsIn(tree, _below(tree, (), APP_DATA, *JAWS_PATH))
	shared = _versionsIn(tree, _below(tree, (), PROGRAM_DATA, *JAWS_PATH))
	if not record or not (users or shared):
		return None
	programs = {
		version: JawsProgram(str(data.get("folder") or ""), str(data.get("productVersion") or ""), str(data.get("fileVersion") or ""))
		for version, data in (record.get("programs") or {}).items()
		if isinstance(data, dict)
	}
	return Place(
		COPY, str(record.get("path") or ""), str(record.get("name") or ""), str(record.get("user") or ""), users, shared, programs,
		list(record.get("leasey") or []), str(record.get("copied") or "").replace("T", " ")[:16],
	)


def _spelled(parts: tuple, topNames: dict) -> tuple:
	"""A path below a version folder, spelled as the assistant asks for it."""
	result = []
	for depth, part in enumerate(parts):
		lowered = part.lower()
		last = depth == len(parts) - 1
		if depth == 0 and not last:
			result.append(topNames.get(lowered, part))
		elif depth == 1 and not last and len(part) == 3 and part.isalpha():
			result.append(lowered)
		elif last:
			result.append(FILE_NAMES.get(lowered, part))
		else:
			result.append(FOLDER_NAMES.get(lowered, part))
	return tuple(result)


def _wantedFiles(tree, root: tuple, tops: set | None) -> list:
	"""``(path in the tree, path below the version folder)`` of the files to copy.

	``tops`` names the only folders that are copied, in small letters; None copies everything.
	"""
	result = []
	queue = [root]
	while queue:
		path = queue.pop()
		folders, files = tree.listing(path)
		below = path[len(root) :]
		for folder in folders:
			if folder.lower() in SKIPPED_FOLDERS or (not below and tops is not None and folder.lower() not in tops):
				continue
			queue.append((*path, folder))
		for file in files:
			result.append(((*path, file), (*below, file)))
	return result


def copy(place: Place, dataDir: str, progress=None) -> dict:
	"""Copy a place's JAWS settings into Linda's settings folder, in place of an earlier copy. Returns the record.

	The earlier copy stays until the new one is complete. Raises SourceError. ``progress(message)`` is
	called from this thread. The files are only read where they are.
	"""
	say = progress or (lambda message: None)
	if place.kind == COPY:
		return readRecord(dataDir)
	target = copyFolder(dataDir)
	building = target + ".new"
	shutil.rmtree(building, ignore_errors=True)
	try:
		tree = openTree(place.kind, place.path)
	except SourceError:
		raise
	try:
		jobs = []
		total = 0
		skipped = []
		userTops = {"settings": "Settings", "scripts": "Scripts"}
		sharedTops = {"settings": "SETTINGS", "scripts": "Scripts"}
		for roots, top, names, only in (
			(place.userRoots, APP_DATA, userTops, None),
			(place.sharedRoots, PROGRAM_DATA, sharedTops, {"settings", "scripts"}),
		):
			for version, root in roots.items():
				destinations: dict = {}
				for path, below in _wantedFiles(tree, root, only):
					try:
						size = tree.size(path)
					except (OSError, KeyError) as error:
						skipped.append(f"{'/'.join(path)}: {error}")
						continue
					if size > MAX_FILE_BYTES:
						skipped.append(f"{'/'.join(path)}: larger than any JAWS settings file, so it was left out")
						continue
					if len(jobs) >= MAX_FILES:
						raise SourceError("There are more files there than a JAWS installation has. Choose the folder Freedom Scientific itself.")
					# Folders whose names differ only in their capitals are one folder in Windows.
					spelled = _spelled(below, names)
					folder: tuple = ()
					for part in spelled[:-1]:
						folder = destinations.setdefault((*(name.lower() for name in folder), part.lower()), (*folder, part))
					jobs.append((path, (top, *JAWS_PATH, version, *folder, spelled[-1])))
					total += size
		if not jobs:
			raise SourceError("The JAWS folders there have no files that can be read.")
		os.makedirs(dataDir, exist_ok=True)
		free = shutil.disk_usage(dataDir).free
		if free < total + SPACE_MARGIN:
			raise SourceError(f"The copy of the JAWS settings needs {total // (1024 * 1024) + 1} MB, and only {free // (1024 * 1024)} MB are free.")
		say(f"Copying {len(jobs)} JAWS files")
		copied = 0
		for path, destination in jobs:
			file = os.path.join(building, *destination)
			try:
				os.makedirs(os.path.dirname(file), exist_ok=True)
				with tree.open(path) as reader, open(file, "wb") as writer:
					shutil.copyfileobj(reader, writer, 1024 * 1024)
				moment = tree.time(path)
				os.utime(file, (moment, moment))
				copied += 1
			except (OSError, zipfile.BadZipFile, NotImplementedError, RuntimeError, EOFError) as error:
				skipped.append(f"{'/'.join(path)}: {error}")
		if not copied:
			raise SourceError(f"None of the JAWS files could be read. The first one: {skipped[0] if skipped else ''}")
		record = {
			"version": RECORD_VERSION,
			"kind": place.kind,
			"path": place.path,
			"name": place.name,
			"user": place.user,
			"copied": datetime.datetime.now().isoformat(timespec="seconds"),
			"files": copied,
			"bytes": total,
			"skipped": skipped[:200],
			"originals": {
				APP_DATA: {version: "/".join((place.path, *root)) for version, root in place.userRoots.items()},
				PROGRAM_DATA: {version: "/".join((place.path, *root)) for version, root in place.sharedRoots.items()},
			},
			"programs": {version: vars(program) for version, program in place.programs.items()},
			"leasey": place.leasey,
		}
		with open(os.path.join(building, RECORD), "w", encoding="utf-8") as stream:
			json.dump(record, stream, ensure_ascii=False, indent="\t")
		_swap(building, target)
		return record
	except OSError as error:
		raise SourceError(f"The JAWS settings could not be copied: {error}") from error
	finally:
		tree.close()
		shutil.rmtree(building, ignore_errors=True)


def _swap(building: str, target: str) -> None:
	"""Put the new copy in the place of the earlier one, which stays if that fails."""
	old = target + ".old"
	shutil.rmtree(old, ignore_errors=True)
	if os.path.isdir(target):
		os.rename(target, old)
	try:
		os.rename(building, target)
	except OSError:
		if os.path.isdir(old):
			os.rename(old, target)
		raise
	shutil.rmtree(old, ignore_errors=True)


def forget(dataDir: str) -> None:
	"""Delete the copy."""
	shutil.rmtree(copyFolder(dataDir), ignore_errors=True)


# -- the version in a Windows program ------------------------------------------------------------------


def programVersion(data: bytes) -> dict:
	"""``{"ProductVersion": ..., "FileVersion": ...}`` from the version resource of a Windows program.

	Windows keeps it as names and values in UTF-16, each value after its name and padded to four bytes.
	"""
	start = data.find("VS_VERSION_INFO".encode("utf-16-le"))
	if start < 0:
		return {}
	block = data[start : start + 16384]
	result = {}
	for name in ("ProductVersion", "FileVersion"):
		at = block.find((name + "\0").encode("utf-16-le"))
		if at < 0:
			continue
		at += (len(name) + 1) * 2
		while block[at : at + 2] == b"\0\0":
			at += 2
		end = at
		while end + 1 < len(block) and block[end : end + 2] != b"\0\0":
			end += 2
		value = block[at:end].decode("utf-16-le", "replace").strip()
		if re.match(r"^\d[\w.,+ -]*$", value):
			result[name] = value.replace(", ", ".")
	return result
