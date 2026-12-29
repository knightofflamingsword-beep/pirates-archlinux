# Land-battle setup HUD labels — UTF-8 migration

**Repository:** \`knightofflamingsword-beep/pirates-archlinux\`  
**Implementation baseline:** \`ebd8bb9767d6d44934faae91ae3205a4ab5ef91b\`  
**Source:** \`src/land/LandBattleSetup.cpp\`  
**Scope:** five standalone HUD labels; outside the historical Package 3 census.

## Migrated operations

The following literal-only labels now use the shared Modern UTF-8 literal adapter:

- \`Ctrl\`
- \`Shift\`
- \`Troop Placement\`
- \`Change start location\`
- \`Start the battle!\`

The consumer uses \`LandBattleSetupText::SetLabel\`, which publishes a complete UTF-8 result only when the active language is Russian, the Pirate Day mode is inactive, and the existing bounded formatter adapter succeeds. Every other case calls the original \`g_textFormatter.SetText(source)\`.

## Compatibility contract

\`PiratesTextFormatter::OnTextFormatted\` is a transforming hook: it performs Pirate Day substitutions and, for Canadian English, may append a phrase. The UTF-8 route is therefore disabled during Pirate Day. Non-Russian languages, including Canadian English, remain on the original formatter path. For Russian outside Pirate Day, the hook has no locale-specific transformation to apply.

The five calls remain at their original positions relative to \`DrawHudText\`, \`DrawHudModel\`, and click-region creation. Text, placement, sizing, highlight behavior, click IDs, input handling, and battle-state transitions are unchanged.

No gameplay, combat, rendering, global formatter, catalogue schema, or translation changes are included.

## Validation

The registered CTest \`game.land_battle_setup.utf8_labels\` runs \`tests/test_land_battle_setup_utf8.py\`. Its C++ harness covers the real shared UTF-8 buffer adapter with a formatter fixture, including Russian UTF-8 output, non-Russian fallback, Pirate Day fallback, invalid/failed formatting, insufficient capacity, and the non-Modern compile path. Its source contract verifies all five production callsites and their HUD draw boundaries.

The normal Linux/Arch production build compiles the actual \`LandBattleSetup.cpp\`. The headless test does not render the battle setup screen and does not claim visual parity.
