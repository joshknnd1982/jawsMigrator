# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.
"""onlinux/web.py for the project's own tests, which bring web pages as NVDA on Windows has them (project_tests.py).

The shared modules ask onlinux/web.py whatever is different about Linda's web pages. With the same answers from the
pages in the tests, everything else in those modules is tested on Linux as well. Linda's own pages, and web.py itself,
are tested in Linda (test_jawsmigrator.py).
"""

PAGE_CLASSES = (("NVDAObjects.IAccessible.chromium", "ChromeVBuf"), ("NVDAObjects.UIA.chromium", "ChromiumUIATreeInterceptor"))


def pageClass():
	import browseMode

	return browseMode.BrowseModeDocumentTreeInterceptor


def activatingClass():
	import browseMode

	return browseMode.BrowseModeTreeInterceptor


def textClass():
	from virtualBuffers.gecko_ia2 import Gecko_ia2_TextInfo

	return Gecko_ia2_TextInfo


def objectClass():
	from NVDAObjects.IAccessible.ia2Web import Ia2Web

	return Ia2Web


def isWeb(obj) -> bool:
	try:
		return isinstance(obj, objectClass())
	except ImportError:
		return False


def isPage(document) -> bool:
	return True


def attributes(obj) -> dict | None:
	return getattr(obj, "IA2Attributes", None)


def landmark(obj) -> str | None:
	return getattr(obj, "landmark", None)


def isGroup(obj) -> bool:
	from controlTypes import Role

	return obj.role == Role.GROUPING


def identity(obj):
	try:
		found = obj.IA2WindowHandle, obj.IA2UniqueID
	except Exception:
		return None
	return found if all(found) else None


def readText(field) -> str | None:
	try:
		if field.value is not None:
			return str(field.value)
	except Exception:
		pass
	try:
		value = field.IAccessibleObject.accValue[field.IAccessibleChildID]
	except Exception:
		return None
	return "" if value is None or not str(value).strip() else str(value)


def afterKeysAreUp(function, *arguments) -> bool:
	return False


def putText(field, text: str) -> bool:
	try:
		field.IAccessibleObject.accValue[field.IAccessibleChildID] = text
	except Exception:
		return False
	return True
