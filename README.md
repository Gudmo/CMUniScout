CMUniScout
===============

This package contains the Python application, browser interface and Windows
launcher. It is not a standalone Windows executable or Android application.

Requirements
------------
Python 3.10 or newer (3.12 recommended), available as "python", and a web browser.
No third-party Python packages or WSL installation are required.

Start on Windows
----------------
1. Extract the entire ZIP into a folder.
2. Open PowerShell in that extracted folder.
3. Run:

   powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\Start-DualCMUniScout.ps1"

CMUniScout starts without loading a save. The browser opens after the server
starts. Click "Open Save Game" to select a CM01/02 .sav, Boss .boss0102 or .gz file.
Your original save is read only; the app creates a separate searchable cache.

Keep the PowerShell window open while scouting. Press Ctrl+C to stop the server.
If you already had an older version open, stop it before launching this version,
then press Ctrl+F5 in the browser to refresh its scripts and styles.

Optional commands
-----------------
Open a particular save at startup:
   .\Start-DualCMUniScout.ps1 -SavePath "C:\path\to\your-save.boss0102"

Use another port:
   .\Start-DualCMUniScout.ps1 -Port 8766

Start from a terminal without the Windows launcher:
   python -m scout serve --open-browser

If "python" is not recognized, install Python and ensure the Python command is
available in a newly opened terminal.

Package contents
----------------
Application, interface, launcher, documentation, extraction utilities and tests.
No personal saves, SQLite caches, game executables, ISO/CAB files or historical
CM CMUniScout source archives are included.

See SCOUT.md for functionality and formula notes.
