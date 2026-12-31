"""Finding JAWS settings on a Windows drive, in a folder and in a zip file, and copying them (windowsFiles.py).

Every file here is made up. The tests need nothing but Python: python -m unittest discover -s linux/tests -p "test_onlinux_windowsFiles.py"
"""

import contextlib
import importlib.util
import os
import stat
import struct
import sys
import tempfile
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _load():
	path = os.path.join(ROOT, "linux", "onlinux", "windowsFiles.py")
	spec = importlib.util.spec_from_file_location("jawsMigrator_windowsFiles", path)
	module = importlib.util.module_from_spec(spec)
	sys.modules[spec.name] = module
	spec.loader.exec_module(module)
	return module


windowsFiles = _load()

CASE_SENSITIVE = sys.platform.startswith("linux")


def versionResource(product: str, file: str) -> bytes:
	"""The part of a Windows program that says its version, as the resource compiler writes it."""

	def text(value):
		return value.encode("utf-16-le") + b"\0\0"

	def padded(data):
		return data + b"\0" * (-len(data) % 4)

	def entry(name, value):
		body = padded(b"\0" * 6 + text(name))[6:] + text(value)
		return padded(struct.pack("<HHH", len(body) + 6, len(value) + 1, 1) + body)

	strings = entry("CompanyName", "Made Up") + entry("FileVersion", file) + entry("ProductVersion", product)
	return b"MZ" + b"\x90" * 200 + padded(b"\0" * 6 + text("VS_VERSION_INFO")) + b"\0" * 52 + strings


USER_FILES = {
	"Settings/enu/Default.JCF": "[Options]\nTypingEcho=2\n",
	"Settings/enu/default.jdf": ".JAWS.jaws.*.*.*.0.0.\n",
	"Settings/enu/notepad.jkm": "[Desktop Keys]\nJAWSKey+F2=X\n",
	"Settings/VoiceProfiles/Default.vpf": "[Options]\n",
	"Transient-Session/junk.txt": "x",
}
SHARED_FILES = {
	"SETTINGS/ENU/DEFAULT.JKM": "[Common Keys]\n",
	"SETTINGS/ENU/confignames.ini": "[ConfigNames]\n",
	"SETTINGS/ENU/SOUNDS/ding.wav": "RIFF",
	"SETTINGS/init/x.ini": "[a]\n",
	"Scripts/ENU/DEFAULT.JSD": ":function X\n",
	"Setup/big.bin": "not a setting",
}


def write(folder, files):
	for name, content in files.items():
		path = os.path.join(folder, *name.split("/"))
		os.makedirs(os.path.dirname(path), exist_ok=True)
		with open(path, "wb") as stream:
			stream.write(content if isinstance(content, bytes) else content.encode("utf-8"))


def under(prefix, files):
	return {f"{prefix}/{name}": content for name, content in files.items()}


def driveFiles():
	"""A Windows drive with two users who have JAWS, one who has not, and the program."""
	return {
		**under("Users/anna/AppData/Roaming/Freedom Scientific/JAWS/2026", USER_FILES),
		**under("Users/Bert Example/appdata/ROAMING/freedom scientific/jaws/2025", USER_FILES),
		"Users/Public/Documents/x.txt": "x",
		**under("ProgramData/Freedom Scientific/JAWS/2026", SHARED_FILES),
		**under("ProgramData/Freedom Scientific/JAWS/2025", SHARED_FILES),
		"ProgramData/Freedom Scientific/JAWS/Common/x.txt": "x",
		"Program Files/Freedom Scientific/JAWS/2026/JFW.EXE": versionResource("2026.2412.12.400", "2026.2412.12.400"),
		"Program Files (x86)/Hartgen Consultancy/a.txt": "x",
		"Windows/System32/x.txt": "x",
	}


class Made(unittest.TestCase):
	def setUp(self):
		self.folder = tempfile.mkdtemp(prefix="jm-windows-")
		self.addCleanup(self._remove)
		self.data = os.path.join(self.folder, "data")

	def _remove(self):
		import shutil

		shutil.rmtree(self.folder, ignore_errors=True)

	def make(self, files, name="source"):
		folder = os.path.join(self.folder, name)
		os.makedirs(folder, exist_ok=True)
		write(folder, files)
		return folder

	def zip(self, files, name="jaws.zip", backslashes=False):
		path = os.path.join(self.folder, name)
		with zipfile.ZipFile(path, "w") as archive:
			for file, content in files.items():
				info = zipfile.ZipInfo(file, (2025, 3, 4, 5, 6, 8))
				if backslashes:
					info.filename = file.replace("/", "\\")
				archive.writestr(info, content)
		return path

	def below(self, *names):
		return os.path.join(self.data, "windows", *names)

	def exact(self, folder, *names):
		"""The names are there with exactly these capitals, whatever this computer's file system thinks."""
		for name in names:
			self.assertIn(name, os.listdir(folder))
			folder = os.path.join(folder, name)
		return folder


class DriveTest(Made):
	def test_each_windows_user_is_one_place(self):
		folder = self.make(driveFiles(), "Windows")
		((found, places),) = windowsFiles.drives([folder])
		self.assertEqual(found, folder)
		self.assertEqual([(place.user, place.versions) for place in places], [("Bert Example", ["2026", "2025"]), ("anna", ["2026", "2025"])])
		self.assertEqual(places[1].programs["2026"].productVersion, "2026.2412.12.400")
		self.assertEqual(len(places[0].leasey), 1)
		self.assertEqual(
			places[1].describe(), "JAWS 2026, 2025, Windows user anna, Windows drive Windows"
		)

	def test_a_drive_with_shared_settings_only(self):
		folder = self.make(under("ProgramData/Freedom Scientific/JAWS/2026", SHARED_FILES))
		((_found, places),) = windowsFiles.drives([folder])
		self.assertEqual(len(places), 1)
		self.assertIn("shared settings only", places[0].describe())

	def test_a_windows_drive_without_jaws_is_named_without_places(self):
		folder = self.make({"Windows/x.txt": "x", "Users/anna/x.txt": "x"})
		self.assertEqual(windowsFiles.drives([folder]), [(folder, [])])

	def test_a_folder_that_is_no_windows_drive_is_left_out(self):
		self.assertEqual(windowsFiles.drives([self.make({"music/x.txt": "x"})]), [])

	def test_xp(self):
		folder = self.make({
			**under("Documents and Settings/anna/Application Data/Freedom Scientific/JAWS/13.0", USER_FILES),
			**under("Documents and Settings/All Users/Application Data/Freedom Scientific/JAWS/13.0", SHARED_FILES),
			"WINDOWS/x.txt": "x",
			"Users/x/y.txt": "x",
		})
		((_found, places),) = windowsFiles.drives([folder])
		self.assertEqual([(place.user, place.versions) for place in places], [("anna", ["13.0"])])
		self.assertTrue(places[0].sharedRoots)

	def test_where_drives_are_looked_for(self):
		media = self.make({"josh/OS/x.txt": "x", "josh/STICK/x.txt": "x"}, "media")
		mnt = self.make({"windows/Users/x.txt": "x"}, "mnt")
		other = self.make({"x.txt": "x"}, "elsewhere")
		folders = windowsFiles.driveFolders((media, mnt), [("/", "ext4"), (other, "fuseblk"), (media, "ext4")])
		self.assertEqual(folders[0], other)
		self.assertIn(os.path.join(media, "josh", "OS"), folders)
		self.assertIn(os.path.join(mnt, "windows"), folders)
		self.assertNotIn("/", folders)

	def test_mounts_are_read(self):
		path = os.path.join(self.folder, "mountinfo")
		with open(path, "w", encoding="utf-8") as stream:
			stream.write(
				"22 1 0:21 / / rw,relatime shared:1 - ext4 /dev/sda2 rw\n"
				"99 22 8:3 / /run/media/josh/My\\040Drive rw,nosuid shared:5 master:1 - fuseblk /dev/sda3 rw\n"
				"nonsense\n"
			)
		self.assertEqual(windowsFiles._mounts(path), [("/", "ext4"), ("/run/media/josh/My Drive", "fuseblk")])


class ChosenTest(Made):
	def test_the_two_folders_of_the_guide(self):
		folder = self.make({
			**under("AppData/Freedom Scientific/JAWS/2026", USER_FILES),
			**under("ProgramData/Freedom Scientific/JAWS/2026", SHARED_FILES),
		})
		(place,) = windowsFiles.placesInFolder(folder)
		self.assertEqual((list(place.userRoots), list(place.sharedRoots), place.user), (["2026"], ["2026"], ""))

	def test_folders_that_do_not_say_whose_they_are(self):
		folder = self.make({
			**under("Freedom Scientific/JAWS/2026", USER_FILES),
			**under("Freedom Scientific - Copy/JAWS/2026", SHARED_FILES),
		})
		(place,) = windowsFiles.placesInFolder(folder)
		self.assertIn("Freedom Scientific", place.userRoots["2026"])
		self.assertIn("Freedom Scientific - Copy", place.sharedRoots["2026"])

	def test_one_version_folder_and_a_folder_inside_it(self):
		folder = self.make(under("JAWS/2026", USER_FILES))
		for chosen in (("JAWS",), ("JAWS", "2026"), ("JAWS", "2026", "Settings"), ("JAWS", "2026", "Settings", "enu")):
			(place,) = windowsFiles.placesInFolder(os.path.join(folder, *chosen))
			self.assertEqual(place.versions, ["2026"], chosen)

	def test_a_whole_drive_chosen_as_a_folder(self):
		places = windowsFiles.placesInFolder(self.make(driveFiles()))
		self.assertEqual([place.user for place in places], ["Bert Example", "anna"])

	def test_the_user_is_told_from_the_folders_names(self):
		(place,) = windowsFiles.placesInFolder(self.make(under("backup/Users/anna/AppData/Roaming/Freedom Scientific/JAWS/2024", USER_FILES)))
		self.assertEqual(place.user, "anna")

	def test_nothing_there(self):
		with self.assertRaises(windowsFiles.SourceError) as caught:
			windowsFiles.placesInFolder(self.make({"music/2026/x.txt": "x"}))
		self.assertIn("There are no JAWS settings in", str(caught.exception))
		with self.assertRaises(windowsFiles.SourceError):
			windowsFiles.placesInFolder(os.path.join(self.folder, "missing"))

	def test_zip_files(self):
		files = {
			**under("AppData/Freedom Scientific/JAWS/2026", USER_FILES),
			**under("ProgramData/Freedom Scientific/JAWS/2026", SHARED_FILES),
		}
		for backslashes in (False, True):
			(place,) = windowsFiles.placesInZip(self.zip(files, f"{backslashes}.zip", backslashes))
			self.assertEqual((list(place.userRoots), list(place.sharedRoots)), (["2026"], ["2026"]))

	def test_a_zip_file_that_leads_outside_itself(self):
		path = self.zip({
			**under("Freedom Scientific/JAWS/2026", USER_FILES),
			"Freedom Scientific/JAWS/2026/Settings/../../../../../evil.txt": "x",
			"/etc/evil.txt": "x",
		})
		(place,) = windowsFiles.placesInZip(path)
		windowsFiles.copy(place, self.data)
		found = [name for _folder, _folders, names in os.walk(self.folder) for name in names]
		self.assertNotIn("evil.txt", found)

	def test_what_is_no_zip_file(self):
		path = os.path.join(self.folder, "no.zip")
		with open(path, "wb") as stream:
			stream.write(b"hello")
		with self.assertRaises(windowsFiles.SourceError) as caught:
			windowsFiles.placesInZip(path)
		self.assertIn("no.zip could not be opened as a zip file", str(caught.exception))

	def test_a_zip_file_with_a_password(self):
		path = self.zip(under("Freedom Scientific/JAWS/2026", USER_FILES))
		with open(path, "rb") as stream:
			data = bytearray(stream.read())
		for signature, offset in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
			at = data.find(signature)
			while at >= 0:
				data[at + offset] |= 1
				at = data.find(signature, at + 4)
		with open(path, "wb") as stream:
			stream.write(data)
		(place,) = windowsFiles.placesInZip(path)
		with self.assertRaises(windowsFiles.SourceError) as caught:
			windowsFiles.copy(place, self.data)
		self.assertIn("password", str(caught.exception))
		self.assertFalse(os.path.exists(self.below()))


class CopyTest(Made):
	def place(self, user="anna"):
		self.source = self.make(driveFiles(), "Windows")
		((_folder, places),) = windowsFiles.drives([self.source])
		return next(place for place in places if place.user == user)

	def snapshot(self, folder):
		result = {}
		for parent, _folders, names in os.walk(folder):
			for name in names:
				path = os.path.join(parent, name)
				with open(path, "rb") as stream:
					result[path] = (os.stat(path).st_mtime_ns, stream.read())
		return result

	def test_the_names_the_assistant_asks_for(self):
		place = self.place()
		before = self.snapshot(self.source)
		said = []
		record = windowsFiles.copy(place, self.data, said.append)
		mine = self.exact(self.below(), "AppData", "Freedom Scientific", "JAWS", "2026", "Settings")
		self.exact(mine, "enu", "Default.jcf")
		self.exact(mine, "enu", "Default.jdf")
		self.exact(mine, "enu", "notepad.jkm")
		self.exact(mine, "VoiceProfiles", "Default.vpf")
		shared = self.exact(self.below(), "ProgramData", "Freedom Scientific", "JAWS", "2026")
		self.exact(shared, "SETTINGS", "enu", "Default.jkm")
		self.exact(shared, "SETTINGS", "enu", "ConfigNames.ini")
		self.exact(shared, "SETTINGS", "enu", "Sounds", "ding.wav")
		self.exact(shared, "Scripts", "enu", "default.jsd")
		self.assertNotIn("Setup", os.listdir(shared))
		self.assertNotIn("Transient-Session", os.listdir(os.path.dirname(mine)))
		self.assertEqual(record["user"], "anna")
		self.assertEqual(record["skipped"], [])
		self.assertTrue(said[0].startswith("Copying "), said)
		self.assertEqual(self.snapshot(self.source), before)
		self.assertEqual(record["originals"]["AppData"]["2026"], self.source + "/Users/anna/AppData/Roaming/Freedom Scientific/JAWS/2026")

	def test_the_copy_is_a_place_again(self):
		windowsFiles.copy(self.place(), self.data)
		place = windowsFiles.copyAsPlace(self.data)
		self.assertEqual((place.kind, place.user, place.versions), ("copy", "anna", ["2026", "2025"]))
		self.assertEqual(place.programs["2026"].fileVersion, "2026.2412.12.400")
		self.assertRegex(place.describe(), r"^JAWS 2026, 2025, Windows user anna, the copy made on \d{4}-\d\d-\d\d \d\d:\d\d from ")
		self.assertEqual(windowsFiles.copy(place, self.data)["user"], "anna")
		windowsFiles.forget(self.data)
		self.assertIsNone(windowsFiles.copyAsPlace(self.data))

	def test_a_new_copy_takes_the_place_of_the_old_one(self):
		windowsFiles.copy(self.place(), self.data)
		(place,) = windowsFiles.placesInFolder(self.make(under("Freedom Scientific/JAWS/2024", USER_FILES), "other"))
		windowsFiles.copy(place, self.data)
		self.assertEqual(windowsFiles.copyAsPlace(self.data).versions, ["2024"])
		self.assertEqual(sorted(os.listdir(self.data)), ["windows"])

	def test_a_copy_that_fails_leaves_the_old_one(self):
		windowsFiles.copy(self.place(), self.data)
		other = self.make(under("Freedom Scientific/JAWS/2024", USER_FILES), "other")
		(place,) = windowsFiles.placesInFolder(other)
		import shutil

		shutil.rmtree(other)
		with self.assertRaises(windowsFiles.SourceError):
			windowsFiles.copy(place, self.data)
		self.assertEqual(windowsFiles.copyAsPlace(self.data).versions, ["2026", "2025"])

	def test_the_copy_can_be_written_where_the_source_can_not(self):
		place = self.place()
		folder = os.path.join(self.source, "Users", "anna")
		for parent, _folders, names in os.walk(folder):
			for name in names:
				os.chmod(os.path.join(parent, name), stat.S_IREAD)
		windowsFiles.copy(place, self.data)
		for parent, _folders, names in os.walk(self.data):
			for name in names:
				self.assertTrue(os.access(os.path.join(parent, name), os.W_OK), name)
		windowsFiles.copy(place, self.data)
		for parent, _folders, names in os.walk(folder):
			for name in names:
				os.chmod(os.path.join(parent, name), stat.S_IREAD | stat.S_IWRITE)

	@unittest.skipUnless(CASE_SENSITIVE, "this computer's file names have no capitals of their own")
	def test_folders_that_differ_in_capitals_only_become_one(self):
		folder = self.make({
			"Freedom Scientific/JAWS/2026/Settings/enu/a.jcf": "[x]\n",
			"Freedom Scientific/JAWS/2026/Settings/ENU/b.jcf": "[x]\n",
		})
		(place,) = windowsFiles.placesInFolder(folder)
		windowsFiles.copy(place, self.data)
		self.assertEqual(sorted(os.listdir(self.below("AppData", "Freedom Scientific", "JAWS", "2026", "Settings", "enu"))), ["a.jcf", "b.jcf"])

	@unittest.skipUnless(CASE_SENSITIVE and hasattr(os, "geteuid") and os.geteuid() != 0, "needs file rights as Linux has them")
	def test_a_file_that_can_not_be_read_is_said(self):
		place = self.place()
		path = os.path.join(self.source, "Users/anna/AppData/Roaming/Freedom Scientific/JAWS/2026/Settings/enu/notepad.jkm")
		os.chmod(path, 0)
		record = windowsFiles.copy(place, self.data)
		self.assertEqual(len(record["skipped"]), 1)
		self.assertIn("notepad.jkm", record["skipped"][0])

	def test_no_space(self):
		place = self.place()
		from unittest import mock

		with mock.patch.object(windowsFiles.shutil, "disk_usage", return_value=mock.Mock(free=1024)):
			with self.assertRaises(windowsFiles.SourceError) as caught:
				windowsFiles.copy(place, self.data)
		self.assertIn("MB are free", str(caught.exception))


class VersionTest(unittest.TestCase):
	def test_order(self):
		self.assertEqual(sorted(["18.0", "2026", "9.0", "2018", "17.0"], key=windowsFiles.versionKey), ["9.0", "17.0", "18.0", "2018", "2026"])

	def test_program_version(self):
		self.assertEqual(
			windowsFiles.programVersion(versionResource("2026, 0, 12, 1", "26.0.12.1")),
			{"ProductVersion": "2026.0.12.1", "FileVersion": "26.0.12.1"},
		)
		self.assertEqual(windowsFiles.programVersion(b"MZ nothing"), {})


if __name__ == "__main__":
	with contextlib.suppress(AttributeError):
		sys.stdout.reconfigure(encoding="utf-8")
	unittest.main()
