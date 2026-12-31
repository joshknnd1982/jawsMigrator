# What the test of the setup window needs: a small desktop without a screen,
# with an accessibility bus, and Orca.
{ pkgs ? import <nixpkgs> { } }:

let
  schemas = p: "${p}/share/gsettings-schemas/${p.name}";
in
pkgs.mkShellNoCC {
  packages = [
    pkgs.python3
    pkgs.speechd
    pkgs.xvfb-run
    pkgs.xorg-server
    pkgs.xdotool
    pkgs.xprop
    pkgs.dbus
    pkgs.marco
    pkgs.orca
    pkgs.at-spi2-core
    pkgs.glib
    pkgs.procps
  ];
  shellHook = ''
    export XDG_DATA_DIRS=${schemas pkgs.marco}:${schemas pkgs.gtk3}:${schemas pkgs.gsettings-desktop-schemas}:''${XDG_DATA_DIRS:-/usr/share}
    export DBUS_SESSION_CONF=${pkgs.dbus}/share/dbus-1/session.conf
  '';
}
