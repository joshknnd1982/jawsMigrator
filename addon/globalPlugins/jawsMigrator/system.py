# JAWS Migration Assistant for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.

"""Which system the assistant runs on: Windows, or Linux inside Linda, the screen reader of Sona Linux.

There is one source for both. On Windows nothing changes. What Linux does in another way is in the
package ``onlinux``, which only the add-on for Linda has (it is in the repository's ``linux`` folder,
see ``linux/make_addon.py``), and is called only where ``LINUX`` is true.
"""

from __future__ import annotations

import os
import sys

LINUX = sys.platform.startswith("linux")


def anyCase(folder: str, *names: str) -> str:
	"""The path of ``names`` in ``folder``. Windows opens a file whatever capitals its name is asked for with; on Linux this
	looks for the names as they are written there."""
	path = os.path.join(folder, *names)
	if not LINUX or os.path.exists(path):
		return path
	path = folder
	for name in names:
		try:
			name = next((found for found in sorted(os.listdir(path)) if found.lower() == name.lower()), name)
		except OSError:
			pass
		path = os.path.join(path, name)
	return path
