# Governor Package 3E — O40/O41 blockade and trader notices

**Audit case:** G3E-15  
**Scope:** O40 (Brig blockade notice) and O41 (trader sighting) only  
**Branch:** `feat/governor-blockade-trader-utf8`  
**Integration base:** `b8300f47c85350bba4caa21c10bb1d1294d4ff60` (upstream `main` after PR #168 / G3E-12)

## Production path

Both operations are emitted from `SpeakToLeader(int cityIndex)`, after the nearest enemy harbour has been selected and its map notice shown. The existing eligibility guard remains unchanged:

- the player allegiance matches the speaking Governor's nation;
- the enemy city is farther than `s_governorBlockadeMinDistance`;
- the speaking city has `CF_HasPort`.

The difficulty split also remains unchanged: Apprentice/Journeyman (0–1) use O41; Adventurer/Rogue/Swashbuckler (2–4) use O40.

### O40 — Brig blockade

The real `SpawnShip(cityIndex, ST_Brig)` producer runs first. Governor then writes destination, tipped-off flag, raider career, maneuverability and the production-selected starting city, and calls `GetShipName`. Only after those operations finish are the exact `NameRecord` snapshots for ship and city plus the enemy nationality saved.

The UTF-8 token order is `Name(ship)`, `Name(city)`, `ListIndex(nationality)`. Both name records retain their grammatical gender and plural metadata. The picture, animation, flash, wrapping, message-box ownership, sound stop and tavern highlight remain outside the formatting fallback.

### O41 — trader sighting

The real `SpawnTradeShip(cityIndex)` path performs its route selection, initial goods setup and name selection. Governor then applies enemy nationality, selects the trader hull using the original three-tier random expression, fills crew, cannons, cargo, maneuverability and gold, and snapshots the completed nationality and ship type.

The UTF-8 token order is `ListIndex(nationality)`, `ListIndex(ship type)`. City ship-tick update, picture, `GF_PassingTime`, all 150 `MoveShip` calls and clearing the flag remain outside the fallback callback. O40 and O41 use distinct `TownUtf8Chain` instances, so a failed chain replays only its own complete message.

For both operations the callback captures immutable formatter arguments and performs only the original `g_textFormatter.SetText` call. It does not rerun ship creation/name selection, RNG, city queries, mission state, flags, movement or presentation actions. Non-Russian and Pirate-Day paths call the original formatter directly and retain the original `WordWrap(40, 0)` path.

## Production-linked test coverage

The existing `formatter_package_3e_governor_check` target now links production `src/game/ShipSpawn.cpp` in addition to the actual Governor, formatter, StringTable, UTF-8 name conversion and WordWrap implementations. Stubs are restricted to the movement observation boundary (`MoveShip`) and UI picture selection (`SetMessagePicture`). The real `GetCityProsperity` and `GetCityNearShip` implementations are linked from `CityEconomy.cpp` and `ShipNavigation.cpp`.

G3E-15 tests cover:

- every difficulty value from Apprentice through Swashbuckler, including the 1/2 split;
- successful O40/O41 spawn and exhausted ship-slot failure for both;
- the three production-selected O41 trader hull classes and resulting ship fields;
- exact Russian O40/O41 output, name metadata, message coordinates and timeout;
- non-Russian and Pirate-Day legacy paths for both messages;
- an injected formatting failure in each message independently, comparing next RNG value, ship count/state, city ticks, flags, movement count, picture, animation, message box and highlight with the successful UTF-8 run.

The CTest source-contract check also verifies producer-before-snapshot ordering, token domains and order, independent chains, unchanged eligibility/difficulty gates, and that fallback callbacks contain only the original formatter call.

## Package 3 implementation ledger

The current merged-main baseline after PR #168 (G3E-12 O34/O35) is **279/325 (85.8%)**, with Governor **37/83 migrated and 46 remaining**. This G3E-15 change proposes two more operations, O40/O41: **281/325** and Governor **39/83**, with 44 remaining, after successful integration and validation.

These counts are provisional until the complete consolidated PR workflow passes. The final integration also contains G3E-14 O37/O38/O39 and O63, for six proposed operations total; do not count any pending operation in merged-main until the final CI is green.

