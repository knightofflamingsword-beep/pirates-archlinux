# Governor Package 3E UTF-8 consolidation

This report tracks the consolidated Governor Package 3E migration PR. It combines the task branches for O45–O52, O75/O76, O77–O82 and O83.

## Included work

- **O45–O52:** daughter invitation, apprentice lesson, dance-failure, and repeat-meeting messages. Production-linked scenarios exercise the original `SpeakToLeader()` paths, UTF-8 publication, legacy locales, fallback, and unchanged gameplay outcomes.
- **O75/O76:** active ultimatum and peace-treaty delivery notices. Ship type/name and destination arguments are snapshotted before typed formatting; route-map, dialog and audio effects remain outside fallback callbacks.
- **O77–O82:** diplomatic mission offer/ultimatum chains. `SpawnDeliveryMission()` names the carrier, then may create privateer hunters whose `GetShipName()` calls overwrite `g_sTmpShipName`; `SpeakToLeader()` restores the carrier's stored `nameIndex` after spawning, without another random draw. A production-linked C12/C13 regression creates a real hunter with a distinct name and verifies that the notice contains the courier's name.
- **O83:** governor farewell templates, including the Russian Modern typed UTF-8 path and legacy replay.

## Integration fixes

- Aligned the O77–O82 test seam declaration/definition so the production-linked harness links.
- Corrected the O45 fixture so its low-rank/hat combination selects O45, and made the initial player-favor baseline explicit for the O50 fail/pass boundary tests.
- Preserved the O72/O73 source-contract boundary while adding the adjacent O45–O52 and O77–O82 helpers and tests.

## Validation

All task-specific runtime and source-contract tests are registered with the Linux CTest target. An earlier consolidated head passed the full Linux build, 325 native CTest cases, and Arch package build. Follow-up review corrections restore the courier name after real hunter creation, add C12/C13 hunter regressions, and guard O75/O76 destination-name snapshots behind the mission-type check. Final-head CI is required to validate these corrections before merge.

## CI linker correction

The first consolidated Linux build reached the Governor test-harness link and reported duplicate definitions for `CreateMendozaQuest(int)` and `DescribeNearbyDeliveryMission(int, int, int)`: the harness had retained stubs after the real `Missions.cpp` object was linked for the O77–O82 mission-spawn tests. Both obsolete stubs have been removed so these references resolve to the production implementations. The rerun must confirm the complete link, native CTest suite, and package build on the updated branch head.


## CI linker correction (second pass)

The next Linux build successfully compiled and linked the game executable and reached the Governor harness link. Linking the real `Missions.cpp` to exercise the production `SpawnDeliveryMission()` also retained unrelated villain-quest code in that translation unit, which referenced `AddVillainQuest()`, `GetRandomDuelingSkill()`, and `UpdateVillainQuestInfo()`. The focused harness intentionally does not link the villain-quest or duel subsystems, and none of the Governor carrier scenarios should enter those paths. Added fail-closed harness stubs for these three unrelated dependencies; the real delivery-spawn implementation remains linked and exercised. The O77–O82 source contract now asserts that all three fail-closed stubs remain present. The complete Linux build, native CTest suite, and package build must be confirmed by the rerun.


## CTest fixture corrections (third pass)

The previous run passed compilation and reached all 325 native tests. It exposed three fixture/contract issues rather than production formatting regressions:

- The O77–O82 production-spawn scenarios reached the real `GetShipName()` loop, but their focused fixture had not populated the ship-name table section selected by `(ship class + nation * 3) * 64`. The fixture now initializes all 64 entries in the exact section used by the spawned carrier, allowing the real spawn and single name lookup to complete deterministically.
- O50 tests use `CF_PromotedThisVisit`, whose existing production promotion branch increments town favor once before the dance. The failed-dance expectation is therefore baseline + 1 (6), and a passing dance adds its own increment (7); only the assertions were corrected.
- The O77–O82 source-contract parser omitted the final CMake foreach item because its line also carried the closing parenthesis. The parser now accepts that CMake syntax.

No production gameplay logic was changed for these corrections. The next CI run must verify all 325 CTest cases and the Arch package build.
