# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.

"""The desktop's notifications, for the assistant's notification history.

On Windows NVDA hears of a notification through UI Automation. Here every program sends its notifications to the
desktop as one kind of message on the session's message bus (``org.freedesktop.Notifications.Notify``), and a program
of the same person may listen for it. This module opens a connection of its own to the bus, asks for those messages
alone, and hands each one to the history. It sends nothing, and it changes nothing about how a notification is shown
or said: Linda says it as before.

The messages are read here directly rather than through GLib, whose monitor connections need a filter that runs in
another thread for every message. Only the start of a message is of interest: the program's name, the number of the
notification it replaces, its title and its text.
"""

from __future__ import annotations

import html
import os
import re
import socket
import struct
import threading
import urllib.parse

RULE = "type='method_call',interface='org.freedesktop.Notifications',member='Notify'"
SIGNATURE = "susssasa{sv}i"
#: A notification with a picture in it can be large; more than this is no notification.
MOST_BYTES = 64 * 1024 * 1024
_TAG = re.compile(r"<[^<>]*>")

_listener = None


class BusError(Exception):
	pass


# -- the message bus's own format ------------------------------------------------------------------------


def _pad(length: int, to: int) -> int:
	return -length % to


def _string(value: str) -> bytes:
	data = value.encode("utf-8")
	return struct.pack("<I", len(data)) + data + b"\0"


def _field(code: int, kind: str, value: bytes) -> bytes:
	return bytes([code, len(kind)]) + kind.encode() + b"\0" + value


def _call(serial: int, interface: str, member: str, signature: str = "", body: bytes = b"") -> bytes:
	"""A method call to the bus itself."""
	fields = b""
	for code, kind, value in (
		(1, "o", _string("/org/freedesktop/DBus")), (2, "s", _string(interface)), (3, "s", _string(member)),
		(6, "s", _string("org.freedesktop.DBus")), *([(8, "g", bytes([len(signature)]) + signature.encode() + b"\0")] if signature else []),
	):
		fields += b"\0" * _pad(len(fields), 8) + _field(code, kind, value)
	head = struct.pack("<cBBBIII", b"l", 1, 0, 1, len(body), serial, len(fields)) + fields
	return head + b"\0" * _pad(len(head), 8) + body


class _Reader:
	"""Values one after another in a message, each at the place its size asks for."""

	def __init__(self, data: bytes, order: str):
		self.data, self.order, self.at = data, order, 0

	def align(self, to: int) -> None:
		self.at += _pad(self.at, to)

	def number(self) -> int:
		self.align(4)
		value = struct.unpack_from(self.order + "I", self.data, self.at)[0]
		self.at += 4
		return value

	def string(self) -> str:
		length = self.number()
		value = self.data[self.at : self.at + length].decode("utf-8", "replace")
		self.at += length + 1
		return value

	def signature(self) -> str:
		length = self.data[self.at]
		value = self.data[self.at + 1 : self.at + 1 + length].decode("ascii", "replace")
		self.at += length + 2
		return value


def _headers(data: bytes, order: str) -> dict:
	"""The text fields of a message's head: 2 interface, 3 member, 4 error, 8 signature."""
	reader, result = _Reader(data, order), {}
	while reader.at < len(data):
		reader.align(8)
		if reader.at >= len(data):
			break
		code = data[reader.at]
		reader.at += 1
		kind = reader.signature()
		if kind in ("s", "o"):
			result[code] = reader.string()
		elif kind == "g":
			result[code] = reader.signature()
		elif kind == "u":
			result[code] = reader.number()
		else:
			break
	return result


def parseNotify(body: bytes, order: str) -> tuple[str, int, str, str]:
	"""``(program, number of the notification it replaces, title, text)`` from the body of a Notify call."""
	reader = _Reader(body, order)
	program, replaces, _icon, title, text = reader.string(), reader.number(), reader.string(), reader.string(), reader.string()
	return program, replaces, title, text


def plain(text: str) -> str:
	"""A notification's text without its marks for bold letters, links and pictures."""
	return " ".join(html.unescape(_TAG.sub(" ", text)).split())


# -- listening -------------------------------------------------------------------------------------------


def _addresses(text: str) -> list:
	"""What to connect to, from ``unix:path=/run/user/1000/bus,guid=...;...``."""
	result = []
	for one in text.split(";"):
		kind, _colon, rest = one.partition(":")
		values = {key: urllib.parse.unquote(value) for key, _equals, value in (part.partition("=") for part in rest.split(","))}
		if kind == "unix" and values.get("path"):
			result.append(values["path"])
		elif kind == "unix" and values.get("abstract"):
			result.append("\0" + values["abstract"])
	return result


def busAddress() -> str:
	address = os.environ.get("DBUS_SESSION_BUS_ADDRESS")
	if address:
		return address
	runtime = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
	return f"unix:path={runtime}/bus"


class Listener(threading.Thread):
	"""Hands every notification to ``heard(program, title, text, replaces)``, from its own thread, until ``stop``."""

	def __init__(self, heard, address: str | None = None):
		super().__init__(name="jawsMigratorNotifications", daemon=True)
		self.heard = heard
		self.address = address or busAddress()
		self.socket = None
		self.stopped = False
		#: Set once notifications are listened for, or it is clear that they can't be.
		self.settled = threading.Event()
		self.error: Exception | None = None

	def _exactly(self, count: int) -> bytes:
		parts, missing = [], count
		while missing:
			part = self.socket.recv(min(missing, 1024 * 1024))
			if not part:
				raise BusError("the message bus closed the connection")
			parts.append(part)
			missing -= len(part)
		return b"".join(parts)

	def _message(self) -> tuple[int, dict, bytes, str]:
		"""The next message: its type, the text fields of its head, its body, and the order of its bytes."""
		start = self._exactly(16)
		order = "<" if start[:1] == b"l" else ">"
		length, _serial, fields = struct.unpack(order + "III", start[4:16])
		if length > MOST_BYTES or fields > MOST_BYTES:
			raise BusError("a message on the bus is too large")
		head = self._exactly(fields + _pad(16 + fields, 8))[:fields]
		return start[1], _headers(head, order), self._exactly(length), order

	def _connect(self) -> None:
		problem: Exception = BusError(f"no message bus at {self.address}")
		for path in _addresses(self.address):
			connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
			try:
				connection.settimeout(10)
				connection.connect(path)
				self.socket = connection
				break
			except OSError as error:
				connection.close()
				problem = error
		if self.socket is None:
			raise problem
		self.socket.sendall(b"\0AUTH EXTERNAL " + str(os.getuid()).encode().hex().encode() + b"\r\n")
		answer = b""
		while not answer.endswith(b"\r\n"):
			answer += self._exactly(1)
		if not answer.startswith(b"OK "):
			raise BusError(f"the message bus refused the connection: {answer.decode('ascii', 'replace').strip()}")
		rules = _string(RULE)
		body = struct.pack("<I", len(rules)) + rules
		self.socket.sendall(
			b"BEGIN\r\n" + _call(1, "org.freedesktop.DBus", "Hello")
			+ _call(2, "org.freedesktop.DBus.Monitoring", "BecomeMonitor", "asu", body + b"\0" * _pad(len(body), 4) + struct.pack("<I", 0)),
		)
		answers = 0
		while answers < 2:
			kind, fields, body, order = self._message()
			if kind == 3:
				raise BusError(f"the message bus answered {fields.get(4)}: {_Reader(body, order).string() if body else ''}")
			answers += kind == 2
		self.socket.settimeout(None)

	def run(self) -> None:
		try:
			self._connect()
			self.settled.set()
			while not self.stopped:
				kind, fields, body, order = self._message()
				if kind != 1 or fields.get(3) != "Notify" or not str(fields.get(8, "")).startswith("susss"):
					continue
				program, replaces, title, text = parseNotify(body, order)
				self.heard(plain(program), plain(title), plain(text), replaces)
		except Exception as error:
			if not self.stopped:
				self.error = error
		finally:
			self.settled.set()
			self._close()
			if self.error is not None:
				_said(self.error)

	def _close(self) -> None:
		connection, self.socket = self.socket, None
		if connection is not None:
			try:
				connection.close()
			except OSError:
				pass

	def stop(self) -> None:
		self.stopped = True
		connection = self.socket
		if connection is not None:
			try:
				connection.shutdown(socket.SHUT_RDWR)
			except OSError:
				pass


def _said(error: Exception) -> None:
	try:
		from .. import debugLog

		debugLog.note(f"the desktop's notifications can't be heard: {type(error).__name__}: {error}")
	except Exception:
		pass


def _keep(program: str, title: str, text: str, replaces: int) -> None:
	from .. import notificationHistory

	# A program that shows how far it is sends the same notification again and again: only the last one is kept.
	activity = notificationHistory.FLOOD_ACTIVITY if replaces else None
	notificationHistory.note(f"{title} {text}", program, activity)


def start() -> None:
	"""Keep the desktop's notifications from now on. Asked again, nothing changes."""
	global _listener
	if _listener is not None and _listener.is_alive():
		return
	_listener = Listener(_keep)
	_listener.start()


def stop() -> None:
	global _listener
	listener, _listener = _listener, None
	if listener is not None:
		listener.stop()
