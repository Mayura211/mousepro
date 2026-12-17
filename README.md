# MousePro 2.0 beta

## Windows 10/11 x64

Download **MousePro_Setup.exe** from [Releases](https://github.com/Mayura211/mousepro/releases). Close any older copies first. The installer adds a Start menu shortcut and starts MousePro in the tray at sign-in by default. Uncheck the startup option during setup to opt out. No Python installation is needed.

Use F10 or the Start menu to reopen settings. To remove the app, exit from the tray and uninstall MousePro in Windows Settings. Your preferences remain available if you reinstall.

## Building from source

Extract all files. Close older MousePro instances. Run Start.cmd with Python 3.11 or 3.12 and internet access on first launch. Build.cmd creates dist\MousePro.exe. Close MousePro before building.

- Rest at the left or right edge of the primary desktop for 180 ms, then slide up or down. Corners are excluded. F9 toggles a silent lock. Hold Ctrl to use locked edges. Higher pixels per percent gives finer control.
- Left controls the default Windows playback endpoint. Right controls the primary monitor. Choose a dropdown device to pin it or press Pin device to freeze the current target. Unpin returns to automatic routing. Selection affects MousePro only. It does not switch audio playback. Missing pins stay offline. Reselect after driver or port changes if needed.
- Sliders apply while you drag; arrow keys and the mouse wheel also work. F9 toggles edge lock, F10 restores the window. Closing hides to tray. Exit removes filters. Preferences live in %LOCALAPPDATA%\MousePro2.
- Enable DDC/CI on compatible monitors. Laptop screens use the Windows (WMI) brightness control. Auto uses TV mode if neither method can read the monitor. A failed write keeps the current mode. If hardware reports success but nothing changes, select TV manually. TV uses a click-through black layer limited to 85% opacity. 100% removes it. Filters reset on Refresh, Clear TV filters, a mode change for that monitor, and exit. They survive audio and monitor changes. Mirrored displays cannot be dimmed independently. Exclusive fullscreen, protected video or HDR may behave differently. HDMI volume controls the Windows output only.

Run python -m unittest. On Windows test two extended displays, default changes, unplug/reconnect a pinned headset, and verify mouse clicks through TV mode. Check F9, F10 and tray exit. The workflow builds on manual dispatch and publishes a prerelease when VERSION changes on main to a new beta tag. Physical hardware checks are pending.

## Quick controls
Click the speaker or sun to open a device mixer. Drag a slider to set that device without changing your pin. Pin selects the target for edge and keyboard controls, without changing Windows playback routing. Escape closes the mixer. The same lists open from the device headings in Settings.

In Controls & keys, optionally enable and customize two global function keys. The defaults are F7 and F8 for volume and Shift + F7 and Shift + F8 for brightness. Steps are two percentage points. Keys remain available to other apps. F9 locks mouse edges only.

## Updating
From beta 6 onward use F10 → Check for updates → Download → Install and restart. A Windows setup progress window appears and MousePro reopens. This updates the installed copy. Portable users who choose this option install a separate copy. No system restart is requested. The SHA-256 check detects corrupted downloads and does not replace publisher signing.
