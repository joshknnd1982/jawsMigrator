# JAWS Migration Assistant for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.

"""Which system the assistant runs on: Windows, or Linux inside Linda, the screen reader of Sona Linux.

There is one source for both. On Windows nothing changes. What Linux does in another way is in the
package ``onlinux``, which only the add-on for Linda has (it is in the repository's ``linux`` folder,
see ``linux/make_addon.py``), and is called only where ``LINUX`` is true.
"""

from __future__ import annotations

import sys

LINUX = sys.platform.startswith("linux")
