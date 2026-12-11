# CMUniScout

**CMUniScout** is a local, read-only scouting application for **Championship Manager 01/02** (`.sav`) and **Boss 01/02** (`.boss0102` / `.gz`) save files.

It imports saves into a fast local SQLite cache so player search, staff search, ratings, and exports work identically across both save formats without ever modifying your original save file.

## Features

- **Dual save-format support** — Automatic detection for compressed/uncompressed CM 01/02 `.sav` files and Boss 01/02 `.boss0102` / `.gz` saves.
- **Player Search** — Filter by club, nationality & second nationality, region, club-based region/country, CM01/02 EU eligibility, division, age, CA/PA, value, wage, reputation, contract status & expiry, transfer/loan listing, Bosman departures, release clauses/fees, squad status, Boss regens, and all 42 playing + 8 hidden attributes.
- **Customizable result columns** — Use the gear above player or staff results to show any available cache columns. Choices are saved separately for each view in the browser session.
- **Player training suggestions** — Each player profile shows copyable Fitness, Tactics, Shooting, Skills, and Goalkeeping intensities, chosen from role-weighted trainable gaps and workload safeguards. The suggestion does not predict CA growth.
- **Interactive Position Pitch & Ratings** — Clickable pitch for conjunctive position search, exact CM Scout 2.00 role ratings (`GK`, `D`, `DM`, `M`, `AM`, `W`, `A`), position-adjusted estimates, and **Projected at PA** rating.
- **Staff Search** — Search all 21 staff attributes and 8 personality traits, separate club & national-team employment checks, exclude retired staff, and rate candidates for any role with transparent attribute weights.
- **Team View & CSV Export** — Inspect club squads and staff lists with sortable columns, or export filtered player results to CSV.

## Quick Start (Windows)

No Python installation is required.

1. Download **`CMUniScout.exe`** from the [Releases](https://github.com/Gudmo/CMUniScout/releases) page.
2. Double-click **`CMUniScout.exe`**.
   - CMUniScout opens in an independent Private/Incognito desktop window (with browser extensions disabled) and no background terminal window.
   - If Windows SmartScreen shows a warning because the executable is unsigned, click **More info → Run anyway**.
3. Click **Open Save Game** and select a `.sav`, `.boss0102`, or `.gz` save file.
   - Your original save is opened read-only; CMUniScout writes a separate `.sqlite` cache next to the executable (or in `%LOCALAPPDATA%\CMUniScout` if the folder is read-only).
4. Close the CMUniScout window when finished — the local server shuts down automatically.

You can also drag and drop an existing `.sqlite` cache onto `CMUniScout.exe` to reopen it directly.

## Running from Source (Python)

Requires **Python 3.10+** (standard library only — no third-party packages needed).

```powershell
# Standalone desktop window (Private mode, extensions disabled)
python -m cmuniscout serve --app-window

# Or open in a regular Private browser window
python -m cmuniscout serve --open-browser
```

Windows PowerShell launcher (supports `-SavePath`, `-CachePath`, `-Port`, `-NoBrowser`):

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\Start-CMUniScout.ps1"
```

## Building `CMUniScout.exe`

```powershell
python -m venv .build-venv
.\.build-venv\Scripts\python.exe -m pip install pyinstaller
.\.build-venv\Scripts\python.exe build_exe.py
```

The standalone executable is written to `dist\CMUniScout.exe`.

## Running Tests

```powershell
python -m unittest discover -s tests -v
```

## Documentation

- [SCOUT.md](SCOUT.md) — Detailed feature notes, formulas, and CLI usage.
- [SCOUT_ARCHITECTURE.md](SCOUT_ARCHITECTURE.md) — Architecture and provider design.
- [BOSS_ATTRIBUTE_MAPPING.md](BOSS_ATTRIBUTE_MAPPING.md) — Boss/CM0102 attribute validation.
- [RELEASE-NOTES.txt](RELEASE-NOTES.txt) — Version history.
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) — Historical reference notes.
