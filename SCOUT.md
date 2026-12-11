# CMUniScout

CMUniScout is a local, read-only scouting application for both original CM
01/02 `.sav` files and Boss 01/02 `.boss0102` files. It uses a normalized
SQLite cache so search, filtering, player display, and export are independent
of the source save format.

## Import

Player Search also supports nationality regions and club-based regions/countries,
EU-eligible nationality (including second nationality), expired contracts,
contracts expiring within 365 days, transfer listing by club or player request,
loan listing, no arranged transfer, Bosman departures and squad status. The
release-clause section filters non-promotion, relegation, non-playing and minimum
fee clauses, with active-clause selection where applicable and a release-fee
range. Value, wage, scout rating and club reputation accept minimum/maximums.

Region groups follow the supplied CM01/02 nation table: UK & Ireland,
Scandinavia (including Finland/Iceland), West/East/South Europe, Africa,
North Africa, Asia, Middle East, North/Central/South America, Caribbean and
Oceania. Nationality matching includes both nationalities; based-region matching
uses the club's country, with free-agent club locations left unknown. Original
CM saves use their own nation eligibility flags; Boss uses the supplied CM01/02
eligibility table. The EU checkbox means game eligibility, including qualifying
EEA/other nations, rather than current political EU membership.

Contract status is evaluated against the save's in-game date. Expired contracts
include the expiry day; expiring means strictly after today and within 365 days.
Listing flags are independent: a player may be both transfer- and loan-listed.
Boss future transfers are scheduled permanent deals (status 19) and Bosman
departures; bids, negotiations, completed deals (status 20) and loan deals are
excluded from this classification. Original CM uses TransferArrangedFor directly.

Restart and reopen a save after upgrading to populate these fields; older caches
show an explanation instead of pretending the new fields have been imported.

Boss division names are taken from the save's loaded and hidden league tables,
with the supplied CM01/02 competition-name table as a fallback for other leagues.
IDs remain stored separately. Startup repairs numeric division labels in existing
player and staff caches; existing names are preserved. Reopening a save imports
its current/custom league names. Unknown IDs are labelled explicitly.

```bash
python3 -m cmuniscout import "Wrexham 2002.boss0102" \
  --output cmuniscout_boss.sqlite

python3 -m cmuniscout import "Wrexham 2001-07-14.sav" \
  --output cmuniscout_cm0102.sqlite
```

## Run the local interface

### Standalone Windows executable (recommended)

Double-click **`CMUniScout.exe`** (downloaded from GitHub Releases or built via
`build_exe.py`). No Python installation is required. CMUniScout starts empty,
opens in an independent Private/Incognito desktop window with browser extensions
disabled, and shuts down automatically when the window is closed. You can also
drop an existing `.sqlite` cache onto `CMUniScout.exe` to open it directly.

Click **Open Save Game** in the window to select a `.sav`, `.boss0102`, or `.gz`
file. No Wrexham save or existing cache is required. Each default launch starts
empty.

### From source (Python / PowerShell)

Start without loading any save using the PowerShell launcher:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\Start-CMUniScout.ps1"
```

An explicit `-SavePath` imports that save, or `-CachePath` opens a specified
existing cache. Relative paths are resolved from the launcher's project folder.
The browser opens after the local server binds its port.

The equivalent Python commands are:

```bash
python -m cmuniscout serve --app-window   # standalone Private desktop window
python -m cmuniscout serve --open-browser # Private browser window
python -m cmuniscout serve cmuniscout_boss.sqlite
```

When running without `--app-window`, open `http://127.0.0.1:8765` and use
`Ctrl+C` to stop it. The service binds only to localhost by default.

Current features:

- a gear above player and staff results for choosing any number of available
  columns; the two views keep separate choices in browser storage
- a copyable training schedule on each player profile, using trainable
  attribute gaps, role weights, Determination, Professionalism, age, Natural
  Fitness, and Injury Proneness; it keeps New Position and New Side at None
- automatic CM 01/02/Boss save-format detection
- compressed and uncompressed CM 01/02 containers
- all 42 CM 01/02 player attributes
- all 12 role/side position values and CM-style position labels
- CA, PA, age, club, nation, wage, value, and job data
- player/club search, club/team listing, position filtering
- independently sortable player and staff tables in Open Team
- attribute minimum filters, sorting, and pagination
- player detail view and CSV export
- all eight CM 01/02 personality traits
- exact CM Scout 2.00 ratings for GK, D, DM, M, AM, W, and A
- clickable position overview with rating-weight highlights
- Staff Search across all 21 non-player attributes
- Team view containing both squad and staff
- nationality, division, contract, free-agent, position-checkbox, age, wage,
  value, reputation, CA/PA, and attribute range filters
- interactive pitch-based position search with strict all-selected-position
  matching
- a player Positions overlay with exact 1–20 proficiency values, position
  components, role weights, and position-adjusted rating estimates
- separate Playing Attributes and Hidden Attributes sections in player display
  and search
- position-adjusted current, natural-position current, and PA-projected
  ratings in the Positions overlay; the first player overlay continues to
  show current raw CM Scout role ratings
- sortable Projected at PA column in the main player results, using the
  PA projection for the player's eligible role set
- staff-specific search with job selection, unemployed-only filtering, and
  separate player/staff controls
- minimum and maximum Home, Current, and World Reputation filters for players
  and staff
- the complete 213-entry CM 01/02 nation table for Boss nation IDs
- corrected staff intrinsic conversion using
  `round((CA + 100 + 2 × intrinsic) / 16)`, clamped to 1–20
- in-browser Open Save Game upload/import and active-cache switching
- clickable, keyboard-accessible sorting in player and staff results, with
  ascending/descending arrows and protection against outdated search responses
- sortable staff Job Rating percentages with the attribute weights shown in
  each staff profile; existing caches gain ratings automatically on startup
- Staff Search excludes retired current jobs and explicit Boss retirement
  markers, even when the person retains their former job (such as scout).
  Announcing a future retirement alone does not exclude staff. Open the Boss
  save again to populate retirement markers in caches imported by older versions.
- the loaded-save description includes the in-game date for Boss and CM01/02
- Boss regenerated-player filtering using the explicit `regen` flag, with a
  Regen marker in results and the recorded original player in the detail view

To use regenerated-player search, restart CMUniScout and reopen a Boss save
using **Open Save Game** (the launcher also imports the save on startup). Tick
**Regenerated players only** in Player Search. Hover over a Regen marker or open
the player to see the original player's name where the save's `from` reference
resolves. Missing references are shown as unavailable rather than inferred.
Generic `generated` and `regenBits` fields are not used to classify regens.
Original CM01/02 regeneration detection is not yet supported. **Regens Only**
remains clickable and shows an explanation when the running server or cache
cannot provide regen data. Older caches remain usable, with regeneration unknown
until reimport.

Staff Job Ratings are CMUniScout estimates calculated from a weighted average
of the job's relevant displayed attributes, divided by 20 and multiplied by 100.
Manager and assistant ratings emphasize tactical knowledge, judgement, motivation
and people management. Coaches emphasize coaching; scouts emphasize judging
ability and potential. Physios use Physiotherapy alone. Unemployed staff show
their best score among manager, assistant, outfield coach, goalkeeping coach,
scout and physio. Player/staff hybrid jobs use their corresponding staff role.
Administrative jobs use the relevant business, resources and management fields.
Unsupported jobs or missing required attributes show an unavailable score.
CA and reputation are not added separately. These scores do not claim to reproduce
in-game stars or hidden medical effectiveness; Physiotherapy 20 scores 100% even
for a low-CA physio. Weights are defined in `cmuniscout/staff_ratings.py` and shown
as percentages in the staff profile.

Staff employment and job roles are separate. **Unemployed staff only** requires
both no club employer and no national-team staff job. National-team players are
not classified as employees solely because they have been called up. The Employer
column shows national teams where applicable, and profiles include the national
role. Restart and reopen the save after upgrading to import these employment
fields; older caches cannot reconstruct national employment from club job alone.

**Recorded Job** filters the saved club role exactly; "unemployed" is removed
from this menu because employment has its own checkbox. **Rate as Scout** in the
separate role-assessment menu rates all matching staff for scouting without
claiming that Scout is their saved or preferred job. To find available scout
candidates, leave Recorded Job unrestricted, tick Unemployed staff only, and
select Rate as Scout. The menu automatically sorts by that role's Job Rating.
The profile and its attribute breakdown use the same selected role. To restrict
the search to people whose saved role already is Scout, select Scout under
Recorded Job as well. No separate preferred-job field was established in the
supplied Boss records. National managers with an unemployed club job are rated
as managers by default, rather than assigned an inferred preference.

Player and staff attribute values use a continuous deep-red (1), orange, yellow,
lime and bright-green (20) gradient. Dirtiness, Injury Proneness and staff
Interference reverse this gradient because lower values are preferable. Reversed
profile fields include a "lower is better" note. The same colours appear in
position key attributes, staff Job Rating breakdowns and attribute search inputs.
Missing or out-of-range values remain neutral rather than receiving a quality
colour. Colouring does not change stored values, search thresholds or ratings.

Boss age now uses its `[year, day-of-year]` birth value, wage uses the active
contract, and negative encoded squad numbers are decoded to their displayed
positive numbers.

CM4/03-04 Sale Value does not exist as a separate stored field in either the
CM 01/02 or Boss source format. CMUniScout leaves it unavailable instead of
misrepresenting Market Value as Sale Value.

The Boss attribute and position arrays map exactly to the CM Scout 2.00 field
ordering: 42 attribute bytes and 12 position bytes. Original CM 01/02 relative
attributes are converted using the formulas in the v2 source.

The raw scout percentages remain exact CM Scout 2.00 formulas. That source
uses position values only as eligibility gates (15 or higher); it does not
apply a familiarity penalty to the displayed role percentage. The Positions
overlay therefore shows both the exact raw percentage and a clearly labelled
position-adjusted estimate. The estimate finds the lowest-penalty transition
from any position the player already knows. Its explicit transition table
models adjacent lines, large line changes, wing changes, and a fixed 50%
goalkeeper/outfield penalty. Opposite-wing changes add 15%; centre-to-wide
adds 8%; wide-to-centre adds 5%. Partial target familiarity and the hidden
Versatility attribute reduce non-goalkeeper transition penalties. A known
position (15–19) has only a 5–1% proficiency penalty, while Natural 20 has no
penalty. This avoids treating an accomplished footballer as having zero
ability outside his known positions, while still penalizing unfamiliar roles.
It does not claim to reproduce an undocumented match-engine formula.

Current at Natural Position removes only the positional-familiarity penalty and
therefore answers how the player rates at proficiency 20 in the selected
position using his current attributes. Projected at PA estimates the scout
rating if CA reaches PA. For Boss saves, it applies the change in each
CA-dependent intrinsic curve to the saved displayed attribute; original CM
saves use their native conversion. Direct attributes, personality and
positions stay at their current values. This is a scenario, not a guaranteed
future score or a mathematical maximum.

Reopen a Boss save after upgrading to recalculate the PA projections in its
SQLite cache. Existing cached projections are not changed on startup.

The training suggestion uses the five category mappings and safe schedule
patterns from the [Boss 01/02 training guide](https://boss0102.com/guides/cm-01-02-training.html).
For outfield players, it scores the trainable gaps using the player's best
scout role weights. It suggests one Intensive category only when Determination
and Professionalism are high enough and age, Natural Fitness, and Injury
Proneness are suitable. Otherwise it suggests the balanced General schedule.
Goalkeepers get Medium Fitness and Tactics with Intensive Goalkeeping. These
thresholds are CMUniScout heuristics, not the game's schedule selection code.
Training does not itself raise CA, and the save cache does not include current
condition, injuries, coaching assignments, or a player's existing schedule.
Use a lighter recovery schedule for short spells when needed.

Staff attributes are not all stored the same way. Adaptability, Determination,
Working With Youngsters, Level of Discipline, and the other direct fields use
their stored 1–20 value. Coaching Goalkeepers, Coaching Outfield Players,
Judging Player Ability, Judging Player Potential, Man Management, Motivating,
Physiotherapy, and Tactical Knowledge are signed intrinsic offsets and use the
staff conversion above. Python/Delphi banker's rounding is retained for exact
half values.

## Design boundary

The CM Scout 3.10 source targets CM4/CM 03/04 and its save parser cannot read
CM 01/02. Its richer search and player-detail workflow informs this UI, while
the CM Scout 2.00 structures define the CM 01/02 binary provider. Boss has a
separate JSON provider. Both feed the same normalized schema.
