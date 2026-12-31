# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.
"""A program with an icon in the system tray, for test_jawsmigrator.py. The icon's name changes every two seconds, as a
temperature monitor's does. It is a StatusNotifierItem, which is what programs on Linux have for this."""

import itertools
import os

from gi.repository import Gio, GLib

ITEM = "org.kde.StatusNotifierItem"
WATCHER = "org.kde.StatusNotifierWatcher"
PATH = "/StatusNotifierItem"
DESCRIPTION = """<node><interface name="org.kde.StatusNotifierItem">
<property name="Category" type="s" access="read"/><property name="Id" type="s" access="read"/>
<property name="Title" type="s" access="read"/><property name="Status" type="s" access="read"/>
<property name="WindowId" type="i" access="read"/><property name="IconName" type="s" access="read"/>
<property name="IconThemePath" type="s" access="read"/><property name="Menu" type="o" access="read"/>
<property name="ItemIsMenu" type="b" access="read"/>
<method name="Activate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
<method name="SecondaryActivate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
<method name="ContextMenu"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
<method name="Scroll"><arg type="i" direction="in"/><arg type="s" direction="in"/></method>
<signal name="NewTitle"/><signal name="NewIcon"/><signal name="NewToolTip"/><signal name="NewStatus"><arg type="s"/></signal>
</interface></node>"""

degrees = itertools.cycle(range(40, 90))
values = {
	"Category": GLib.Variant("s", "Hardware"), "Id": GLib.Variant("s", "temperatures"), "Status": GLib.Variant("s", "Active"),
	"WindowId": GLib.Variant("i", 0), "IconName": GLib.Variant("s", "dialog-information"), "IconThemePath": GLib.Variant("s", ""),
	"Menu": GLib.Variant("o", "/NO_DBUSMENU"), "ItemIsMenu": GLib.Variant("b", False), "Title": GLib.Variant("s", "Temperature 39 degrees"),
}
bus = Gio.bus_get_sync(Gio.BusType.SESSION)
name = f"{ITEM}-{os.getpid()}-1"


def change():
	values["Title"] = GLib.Variant("s", f"Temperature {next(degrees)} degrees")
	bus.emit_signal(None, PATH, ITEM, "NewTitle", None)
	return True


def tell(*_arguments):
	"""Tell the desktop's tray of the icon; again a second later while there is no tray."""
	try:
		bus.call_sync(WATCHER, "/StatusNotifierWatcher", WATCHER, "RegisterStatusNotifierItem", GLib.Variant("(s)", (name,)), None, Gio.DBusCallFlags.NONE, 2000)
	except GLib.Error:
		return True
	print("in the tray", flush=True)
	return False


bus.register_object(PATH, Gio.DBusNodeInfo.new_for_xml(DESCRIPTION).interfaces[0], lambda *call: call[-1].return_value(None), lambda *asked: values[asked[4]], None)
Gio.bus_own_name_on_connection(bus, name, Gio.BusNameOwnerFlags.NONE, lambda *_a: GLib.timeout_add(1000, tell), None)
GLib.timeout_add(2000, change)
GLib.MainLoop().run()
