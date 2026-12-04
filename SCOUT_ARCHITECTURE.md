# CMUniScout architecture and source assessment

## Historical source roles

CM CMUniScout 2.00 supplies the correct CM 01/02 record definitions, SI container
reader, relative-attribute conversions, position naming, and original scout
rating concepts. Its parser is structurally compatible with the supplied CM
01/02 reference save.

CM CMUniScout 3.10 is not a newer parser for the same format. It is a separate CM4
and CM 03/04 application. Its useful contribution is the richer product model:

- broad attribute filtering and sortable results
- player detail view
- team-based search
- shortlist import/export
- explicit database/entity separation
- support for multiple database versions behind a common UI

CMUniScout follows that separation without coupling the UI to either source
format.

```text
CM 01/02 .sav ──> CM01 provider ──┐
                                  ├─> normalized SQLite ─> search API ─> local UI
Boss .boss0102 ─> Boss provider ──┘
```

## Provider boundary

Each provider is responsible for:

1. identifying and validating its container;
2. reading native entities and cross-references;
3. converting positions and attributes to the common CM 01/02 naming model;
4. producing normalized player records.

The search service does not inspect native files. It operates only on the
normalized cache, making feature behavior identical for both formats.

## Confirmed Boss/CM mapping

The v2 `TPlayer` definition contains 12 consecutive signed position bytes and
42 consecutive attribute bytes. Boss stores Base64 values that decode to
exactly 12 and 42 bytes. The ordering was validated statistically against the
named Boss intrinsic fields: every tested field's strongest correlation was at
its expected v2 byte index. See `BOSS_ATTRIBUTE_MAPPING.md`. The decoded Boss
attribute values are already display-scale values; original CM 01/02 applies
the v2 high/low relative-attribute formulas during import.

## Implemented through v0.4

- automatic source detection
- CM container type 3 and type 4/RLE parsing
- CM fixed-record and pointer/index joins
- Boss GZIP/nested-JSON parsing
- normalized caches for both supplied saves
- all player attributes and positions
- team/player search, minimum attribute filters, sorting, paging
- player details and CSV export
- player and staff search providers
- team squad/staff view
- seven exact CM CMUniScout 2.00 position ratings with interactive weight display
- personality, contract, reputation, division, nationality, and free-agent data
- localhost-only standard-library web service
- horizontal clickable position pitch in player search, with conjunctive
  matching across every selected pitch position
- player Positions overlay with proficiency colours, exact raw CM CMUniScout
  ratings, and separately labelled transition-based position estimates
- visible and game-hidden player attributes separated in detail and search
- staff intrinsic conversion shared by Boss and original CM providers
- embedded canonical CM nation table used by the Boss provider
- potential-position and PA-projected role ratings
- sortable PA-projected Max CMUniScout Rating in the main player list
- browser save upload routed through the same format detector and import layer

## Next increments

1. Saved filter profiles and multi-player comparison.
2. Configurable role weightings and an optional user-selectable position
   adjustment model; the exact CM CMUniScout v2 formula remains the baseline.
3. Native CM 01/02 shortlist read/write; a separate Boss shortlist export only
   if Boss exposes a stable import format.
4. Contract status, transfer status, release clauses, and expiry filters.
5. Packaged Windows executable after dependency and code-signing decisions.

CM CMUniScout 3.10's CM4/03-04 provider is intentionally not enabled in v0.1. It can
be added as a third provider without altering the search layer.
