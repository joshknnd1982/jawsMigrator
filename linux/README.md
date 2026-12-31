# JAWS Migration Assistant for Linda, on Sona Linux

The assistant brings your JAWS settings from Windows into Linda, the screen reader of Sona Linux. It also gives Linda commands
that JAWS users know, such as speech history and QuickSettings. This is the same add-on that runs in NVDA on Windows. Linda is
NVDA's own source brought to Linux.

JAWS itself does not run on Linux, so the settings come from your Windows computer. They are only read there. Nothing on Windows
is changed.

## Put it into Linda

1. Install the package `jawsmigrator-linda`.
2. Open the applications menu and start "Add JAWS Migration Assistant to Linda". A small window says what was done. Press Enter
   to close it.
3. Restart Linda: press Linda+Q, choose Restart, and press Enter.

In a terminal, `jawsmigrator-linda-setup` does the same as the menu entry, and says it there.

After an update of the package, do steps 2 and 3 again. An add-on belongs to one person, so everybody who uses the computer
does this for themselves.

About ten seconds after the restart, the assistant asks once whether you want to start. After that it only opens when you ask.

## Bring your JAWS settings here

There are three ways. Use the one that fits.

### Windows is on this computer, or on a drive you can connect

1. Open the file manager and go to the Windows drive, so that its folders are shown. The desktop may ask for your password.
2. Open the assistant: press Linda+Shift+J, then M.
3. The first step lists the JAWS settings of every Windows user on that drive. If you opened the drive just now, press the
   button Look again.

If the drive does not open, there are two usual reasons. Windows may be asleep instead of off: start Windows, hold Shift, and
choose Shut down. Or the drive is locked with BitLocker: the file manager then asks for the recovery key.

### Windows is on another computer

You copy two folders. On the Windows computer:

1. Make a new folder on a USB drive, for example with the name JAWS copy. In it, make two folders with the names AppData and
   ProgramData.
2. Press Windows+R, type `%APPDATA%` and press Enter. Copy the folder Freedom Scientific from there into your folder AppData.
   These are your own settings.
3. Press Windows+R, type `%PROGRAMDATA%` and press Enter. Copy the folder Freedom Scientific from there into your folder
   ProgramData. These are the settings that everybody on that computer shares. Without them, the assistant does not know what
   JAWS does on its own, and less comes over.

On this computer:

1. Connect the USB drive.
2. Open the assistant: press Linda+Shift+J, then M.
3. Press the button Choose a folder, and choose the folder JAWS copy. To type its place, press Control+L first,
   and press Enter at the end. If the window stays open, press Enter again: each time, it first closes a list of suggestions.

### A zip file

Make the folder JAWS copy as above. On Windows, open the menu of the folder with Shift+F10 and choose Compress to ZIP file. Bring
the file here in any way you like. In the assistant, press the button Choose a zip file.

JAWS's files belong to Freedom Scientific and to you. Do not give the copy to other people.

## The steps of the assistant

Every step has the buttons Back, Next and Cancel. Linda says the name of the step. Long texts are in boxes that you read with the
arrow keys. Where you choose one of several things, the arrow keys move and the Space bar chooses. Nothing in Linda changes before
you press Migrate in the last step.

1. Where your JAWS settings are. Next copies them into Linda's settings folder. The other steps read this copy.
2. System check. Which JAWS version and language to bring over, when there is more than one.
3. Which JAWS settings. Your own with the shared ones, as JAWS uses them, or only one of the two.
4. What was found.
5. Choose what to migrate. Settings, voices, settings for single programs, dictionaries, punctuation, keyboard commands, and a
   copy of the JAWS files.
6. Where the JAWS settings go. In Linda's normal configuration, or in a separate configuration profile.
7. Voices.
8. ClassicSpeech and Sounds. These two are only there when you have ClassicSpeech.
9. Keyboard commands. Which keyboard layouts, and whether JAWS's keys may take keys that Linda uses for something else.
10. Add-ons. What there is for Linda, and how to get it.
11. Ready to migrate. What will happen. Press Migrate.

Linda's settings and add-ons are backed up first. At the end you can open the report. It lists everything that came over,
everything that did not, and why.

To choose single settings, schemes, voices and keyboard layouts, open Linda's menu, Preferences, JAWS Migration Assistant
settings.

To go back, open Linda's menu, Tools, JAWS Migration Assistant, Restore Linda settings from a backup.

## What becomes of what

- JAWS's Insert key becomes the Linda key. In JAWS's laptop layout, Caps Lock becomes the Linda key too.
- Eloquence becomes OpenEVV, which is Linda's voice like Eloquence. You keep the same person and the same speed. OpenEVV has
  names of its own for some of them: Shelley, for example, can be called Adult Female 1.
- Other JAWS voices, such as Vocalizer or the voices of Windows, do not exist on Linux. The assistant offers the voices Linda has,
  the one you use now first. You can also keep your voice as it is.
- Settings for single programs become configuration profiles of Linda. They turn on in the programs with the same name, such as
  Firefox, Chrome, Thunderbird and LibreOffice. For programs that only Windows has, the profile is made but never turns on.
- Dictionary rules, punctuation, quick navigation keys and the rest come over as they do in NVDA.
- Your JAWS scripts can't run in Linda. A copy is kept, and the report lists them.

## ClassicSpeech

Speech and sound schemes, voice aliases and JAWS's sounds need the add-on ClassicSpeech. For Linda it is a package of its own,
`classicspeech-linda`. Install it, start "Add ClassicSpeech to Linda" in the applications menu, and restart Linda. Then open the
assistant again, and it brings those over too. The assistant does not install it for you, as it does on Windows.

## The assistant's own commands

Press Linda+Shift+J. You hear JAWS's sound for its layers, or a beep. Then press one more key:

- M: open the assistant
- O: choose which JAWS items to import
- G: Linda's Input Gestures dialog
- P: turn the JAWS settings profile on or off
- K: say what a JAWS keystroke does in Linda. Press the JAWS keystroke after it
- S: JAWS sounds in the place of Linda's own, on or off. This needs ClassicSpeech
- A: copy all JAWS sounds into ClassicSpeech
- C: how to add ClassicSpeech
- R: open the last migration report
- B: restore Linda's settings from a backup
- U: check for updates
- I: the versions of your JAWS settings, of the system and of Linda
- L: save Linda's log as a zip file in your documents folder
- V: the name and version of the program you are in
- Shift+V: the version details, to read
- Control+V: the version details, to the clipboard
- H: speech history. Control+H copies it, and Shift+H clears it
- N: notification history. Shift+N says the last notification again
- F11 or Print Screen: screen curtain on or off, which JAWS calls Screen Shade
- Shift+F11: say whether the screen curtain is on
- Control+F11 or Control+Print Screen: screen curtain on, also each time Linda starts
- T: start a Remote Access session, or end it. The link for the other person goes to the clipboard
- Shift+T: control another computer, with the link on the clipboard
- Control+T: copy the link again
- Question mark or F1: this list

Any other key leaves the list of commands. Linda's Input Gestures dialog has every command under JAWS Migration Assistant, and
there you can give each one its own keys.

QuickSettings shows the settings of the program you are in, and saves them for that program alone. JAWS's own key for it is
Insert+V, which Linda uses for something else. To have it open QuickSettings, check "When Linda already uses a keystroke for
something else, use the JAWS command instead" in the step Keyboard commands. Or give "Opens QuickSettings" a key of its own in
Linda's Input Gestures dialog.

## What the assistant does while you work

These are on until you turn them off in Linda's settings, under JAWS Migration Assistant:

- A control's type and state is said once, also when its label repeats them.
- Quick navigation says where you land without the region or list around it.
- Links are said as in JAWS: "same page" only for a link to a place on the same page.
- An empty edit field with a hint in it says "blank, placeholder" and the hint.
- Regions, groups and lists on web pages have JAWS's words, such as "main region" and "list of 2 items".
- Windows and pages of Chrome and Chromium are said by their titles.
- Alt+Left and Alt+Right in a web browser say "Back" and "Forward".
- Linda's Elements List shows links as JAWS's Links List does. Each of JAWS's list keys opens its own list.
- Down Arrow goes into the suggestions that an edit field on a web page shows.
- Space and Enter also work on a check box on a web page that only stands for the real one inside it.
- The arrow keys stay in an edit field on a web page at its start and end.
- Tab to a tab or a toolbar button on a web page stays in browse mode.
- The rate, pitch and volume of the voice are the same in every program.
- "Linda is ready." is said when Linda has started.
- Items in lists are said without row and column.
- When you come to the files in the file manager, the file is said without its position, such as "1 of 3". It is said as you move.
- A program's icon in MATE's panel is said when you move to it, not each time the program changes it.

"Unloading Linda" at the end is off until you turn it on, or your JAWS settings turn it on.

## What is not here, and why

These belong to Windows or to a program of Windows:

- Everything for Microsoft Outlook: its message list, messages, status bar and pictures. Outlook for Windows does not run here.
- Drive letters. Drives have none on Linux.
- The keys and the icons of the Windows system tray and taskbar. Here, Super+B opens Sona's System Tray list, and Enter opens a
  program's menu there. The icons in MATE's panel answer Enter themselves.
- Going back to your window when the screen reader starts on the taskbar. This desktop does not put you there.
- Audio ducking, which is D after NVDA+Shift+J on Windows. Windows lowers the sound of other programs. Linda has no such setting.
- What the assistant does for other add-ons of NVDA: System Tray List, MS Edge Discard Announcements, Enhanced Control Support,
  Columns Review and Emoticons. They are for NVDA on Windows.
- Notes in the log about slow typing in Windows 11's Notepad, and keeping documents from building their whole text at every key.

These correct something that Linda does right by itself:

- "alert" for an alert with nothing in it.
- Backspace that says what it deletes in slow programs.
- Reading by sentence on web pages.
- ClassicSpeech's "Page ready" for pages that load before the screen reader is ready.

The assistant does not download or install anything here. A new version comes as a new package, and so does ClassicSpeech.
The other add-ons it recommends on Windows are only for NVDA on Windows. The step Add-ons lists them.

The report lists these parts too, and every JAWS setting that Linda has nothing for.

## Where things are kept

Everything is in the folder `~/.config/linda/jawsMigrator`:

- `windows`: the copy of your JAWS settings that the assistant works with. You can delete it when you are happy with the result.
  The keystroke helper and the import of single items need it.
- `backups`: Linda's settings and add-ons as they were before each migration.
- `migrations`: the reports.
- `archive`: the copy of your JAWS files that belongs to each migration.
- `debug.log`: notes for finding faults.

These files can be private. Look at a log before you send it to somebody.

## Take it out

Start "Add JAWS Migration Assistant to Linda" again, press Tab to come to "Take JAWS Migration Assistant out of Linda", and press
Space. Or run `jawsmigrator-linda-setup --remove`. What the assistant brought into Linda stays. To go back to Linda as it was, first
restore the backup from before your first migration.

An assistant that you put into Linda in another way is not touched without asking. If you say yes, the copy that was there is kept
in another folder, and the message says where.

## What was tested, and what was not

Programs tested this, not a person. They ran Linda on a screen that nobody sees, worked it by keyboard alone, and wrote down what
it said. The JAWS settings in these tests were made up. Tested were:

- the whole assistant, from the first step to the report, with a Windows drive, a copied folder and a zip file
- the settings, the voice, the dictionary rules, the punctuation and the keystrokes afterwards, in use
- going back to the backup
- the same with ClassicSpeech for Linda
- the assistant's pages in Linda's settings, and its commands
- web pages in Firefox and in Chromium
- a Remote Access session in both directions, on one computer
- a program's icon in MATE's panel, the file manager Caja, and Sona's own list of windows
- putting the assistant into Linda and taking it out, with Linda and with Orca

Not tested:

- real JAWS settings on Linux. On Windows, people use the assistant with theirs.
- a Windows drive with BitLocker
- the KDE desktop, and any other desktop that uses Wayland
- Google Chrome and Microsoft Edge for Linux. Only Chromium was tested, which both are made from.
- braille
- a Remote Access session over the internet

## Who made it

Josh Kennedy made the assistant for NVDA, and brought it to Linda. It is free software under the MIT License.

The guide for NVDA on Windows says more about every part: [the whole guide](../README.md).
