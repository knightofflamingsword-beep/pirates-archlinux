# TreasureMaps UTF-8 migration

## Scope

This migration covers the five formatter operations in src/quest/TreasureMaps.cpp:

| UI text | Formatter operation | Typed arguments |
| --- | --- | --- |
| none... | FormatUtf8Literal("none"), then append the original ... | None |
| Search near the closest city | FormatUtf8 with CITYNAME | CITYNAME: __PER, supplied as a validated NameRecord |
| Search in a direction from the closest city | FormatUtf8 with DIRECTION and CITYNAME | DIRECTION: __VAR list index; CITYNAME: __PER NameRecord |
| Previous page label | FormatUtf8Literal("Previous") | None |
| Next page label | FormatUtf8Literal("Next") | None |

DIRECTION is deliberately represented by Utf8FormatArgument::ListIndex, not Number. The Russian text.ini defines it as an eight-entry __VAR token. CITYNAME is a __PER token and therefore travels through Utf8FormatName::TryCreate with its gender metadata.

## Compatibility and publication

The new path is used only for LANGUAGE_RUSSIAN when the caller's destination and capacity exactly match TextFormatter's configured output buffer, the formatter and global string-table pointers agree, and the active table reports IsUtf8Catalogue(). Other languages, an active Pirate Day flag, a missing or mismatched table, a legacy catalogue, an output-buffer mismatch, invalid name metadata, token-formatting errors, and output-capacity failures retain the original complete SetText calls.

The no-map label is treated as one logical result. The helper formats translated none, appends the three ASCII periods to a local Utf8Text, and copies the completed value to the destination only after all operations succeed. It never publishes none and then partially appends the suffix.

All helper functions accept an explicit destination and capacity. CopyUtf8TextToBuffer is the sole publication step, so a failed format or insufficient capacity leaves the caller's buffer unchanged. The call sites continue to pass the game's g_strBuffer and its full capacity.

## Preserved behavior

The migration does not change closest-city selection, direction calculation, quest flags, rendering coordinates, draw order, page-hover behavior, or page navigation. The original source strings and complete legacy fallback argument order are preserved.

No changes are made to DescribeMapFeature, map generation, quest state, assets, localization catalogues, shared formatter APIs, or CMake configuration.

## Tests

tests/test_treasure_maps_utf8_migration.py checks the five call sites and their fallbacks, reads the actual CITYNAME and DIRECTION definitions and direction ordering from Russian text.ini, and obtains the static Russian labels from strings.tsv.

Its C++ harness extracts the production TreasureMaps helper functions and the production TextFormatter::FormatUtf8Literal / TextFormatter::FormatUtf8 implementations. It links the production Utf8FormatName bridge and UTF-8 primitives. The harness covers literal labels, atomic none... composition, typed name/list-index expansion, language/catalogue gates, invalid arguments, and undersized destinations. The formatter itself is not reimplemented in the test.

Validation commands:

    python -m unittest tests.test_treasure_maps_utf8_migration -v
    python -m unittest discover -s tests -p "test_*.py" -v
    ./build.sh
    ctest --test-dir build/linux --output-on-failure
