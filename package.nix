# The JAWS Migration Assistant for Linda, the screen reader of Sona Linux
# (NixOS), which is NVDA's own source brought to Linux.
#
#   share/linda/addons/jawsMigrator   the add-on, as Linda wants it
#   bin/jawsmigrator-linda-setup      puts it into the add-ons of the person
#                                     who runs it, updates it, or takes it out
#
#   pkgs.callPackage ./package.nix { }
{
  lib,
  stdenvNoCC,
  copyDesktopItems,
  desktop-file-utils,
  gobject-introspection,
  gtk3,
  makeDesktopItem,
  python3,
  wrapGAppsHook3,
}:

let
  version = lib.removePrefix "version = " (
    lib.findFirst (lib.hasPrefix "version = ") (throw "addon/manifest.ini names no version") (
      lib.splitString "\n" (builtins.readFile ./addon/manifest.ini)
    )
  );
in
stdenvNoCC.mkDerivation {
  pname = "jawsmigrator-linda";
  inherit version;

  src = lib.fileset.toSource {
    root = ./.;
    fileset = lib.fileset.unions [
      ./LICENSE
      ./README.md
      ./addon
      ./linux
      # The imitation of NVDA that the tests of linux/tests use.
      ./tests/nvdaStubs.py
    ];
  };

  strictDeps = true;
  nativeBuildInputs = [
    copyDesktopItems
    desktop-file-utils
    gobject-introspection
    # markdown makes the add-on's help from the guides.
    (python3.withPackages (packages: [ packages.markdown ]))
    wrapGAppsHook3
  ];
  buildInputs = [
    gtk3
    (python3.withPackages (packages: [ packages.pygobject3 ]))
  ];

  dontConfigure = true;
  dontBuild = true;

  desktopItems = [
    (makeDesktopItem {
      name = "jawsmigrator-linda-setup";
      desktopName = "Add JAWS Migration Assistant to Linda";
      comment = "Puts the add-on that brings JAWS settings from Windows into the screen reader Linda, or updates it";
      exec = "jawsmigrator-linda-setup --window";
      icon = "preferences-desktop-accessibility";
      categories = [
        "Utility"
        "Accessibility"
      ];
    })
  ];

  facts = builtins.toJSON {
    addon = "jawsMigrator";
    title = "JAWS Migration Assistant";
    command = "jawsmigrator-linda-setup";
    inherit version;
    source = "@out@/share/linda/addons/jawsMigrator";
    after = "Then open it from the Linda menu, Tools, JAWS Migration Assistant. Its first step asks where your JAWS settings are.";
    kept = "What it brought into Linda stays, and so do its backups and reports, in the folder jawsMigrator in Linda's settings folder.";
  };
  passAsFile = [ "facts" ];

  installPhase = ''
    runHook preInstall
    mkdir -p $out/bin $out/share/linda/addons $out/share/linda/setup $out/share/doc/jawsmigrator-linda
    python3 linux/make_addon.py $out/share/linda/addons/jawsMigrator
    substitute "$factsPath" $out/share/linda/setup/jawsmigrator.json --subst-var out
    substitute linux/linda_setup.py $out/bin/jawsmigrator-linda-setup \
      --replace-fail '@facts@' "$out/share/linda/setup/jawsmigrator.json"
    chmod 755 $out/bin/jawsmigrator-linda-setup
    cp LICENSE linux/README.md $out/share/doc/jawsmigrator-linda/
    runHook postInstall
  '';

  doInstallCheck = true;
  installCheckPhase = ''
    runHook preInstallCheck
    python3 -m unittest discover -s linux/tests -p "test_onlinux*.py" -v
    python3 linux/tests/test_setup.py $out jawsmigrator-linda-setup
    desktop-file-validate $out/share/applications/*.desktop
    runHook postInstallCheck
  '';

  meta = {
    description = "Add-on for the screen reader Linda: brings JAWS settings, voices and keystrokes over from Windows, and JAWS's own commands";
    longDescription = ''
      Reads the settings of JAWS from a Windows drive, or from a folder or zip
      file copied from Windows, and brings what you choose into Linda: Settings
      Center options, voices, dictionaries, punctuation, keystrokes and settings
      for single programs, with ClassicSpeech also schemes and sounds. Linda's
      settings are backed up first, and a report tells what came over and what
      did not. JAWS's files are only read.

      It also gives Linda commands that JAWS users know: speech history,
      notification history, QuickSettings, screen shade and more. The command
      jawsmigrator-linda-setup, or the menu entry "Add JAWS Migration Assistant
      to Linda", puts it into the add-ons of the person who runs it.
    '';
    homepage = "https://github.com/joshknnd1982/jawsMigrator";
    changelog = "https://github.com/joshknnd1982/jawsMigrator/blob/main/README.md";
    license = lib.licenses.mit;
    platforms = [ "x86_64-linux" ];
    mainProgram = "jawsmigrator-linda-setup";
  };
}
