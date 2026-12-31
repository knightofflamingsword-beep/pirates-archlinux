# Governor Package 3E UTF-8 consolidation

This report tracks the consolidated Governor Package 3E migration PR. It combines the task branches for O45–O52, O75/O76, O77–O82 and O83.

## Included work

- **O45–O52:** daughter invitation, apprentice lesson, dance-failure, and repeat-meeting messages. Production-linked scenarios exercise the original `SpeakToLeader()` paths, UTF-8 publication, legacy locales, fallback, and unchanged gameplay outcomes.
- **O75/O76:** active ultimatum and peace-treaty delivery notices. Ship type/name and destination arguments are snapshotted before typed formatting; route-map, dialog and audio effects remain outside fallback callbacks.
- **O77–O82:** diplomatic mission offer/ultimatum chains. The real `SpawnDeliveryMission()` supplies the carrier and performs its existing single ship-name generation; typed text formatting does not repeat gameplay or ship-name side effects.
- **O83:** governor farewell templates, including the Russian Modern typed UTF-8 path and legacy replay.

## Integration fixes

- Aligned the O77–O82 test seam declaration/definition so the production-linked harness links.
- Corrected the O45 fixture so its low-rank/hat combination selects O45, and made the initial player-favor baseline explicit for the O50 fail/pass boundary tests.
- Preserved the O72/O73 source-contract boundary while adding the adjacent O45–O52 and O77–O82 helpers and tests.

## Validation

All task-specific runtime and source-contract tests are registered with the Linux CTest target. The consolidated branch's full Linux build and CTest result are pending for this exact integration commit; earlier task-branch checks are not treated as validation of the combined result.

## CI linker correction

The first consolidated Linux build reached the Governor test-harness link and reported duplicate definitions for `CreateMendozaQuest(int)` and `DescribeNearbyDeliveryMission(int, int, int)`: the harness had retained stubs after the real `Missions.cpp` object was linked for the O77–O82 mission-spawn tests. Both obsolete stubs have been removed so these references resolve to the production implementations. The rerun must confirm the complete link, native CTest suite, and package build on the updated branch head.
