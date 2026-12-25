# Historical provenance of `DeliveryMission` records for `MT_NationAttacksTown`

**Status:** accepted read-only follow-up; Package 3D B1 and the shared Package 3E B1 reachability question are resolved for the unmodified stock game path.  
**Repository baseline:** `knightofflamingsword-beep/pirates-archlinux@e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`  
**Upstream reconstruction snapshot:** `Pannoniae/pirates@cf50b1ac9003b4e1660f061cb8e7bd763b317902`  
**Scope:** read-only source and historical-provenance analysis. No implementation or save-format changes.

## 1. Conclusion

For the ordinary, unmodified game flow, an active `g_deliveryMissions` record of type `MT_NationAttacksTown` is not produced. The monthly invasion is created as a `Mission` in `g_missions`, not as a `DeliveryMission` in `g_deliveryMissions`.

The `MT_NationAttacksTown` case inside `DescribeNearbyDeliveryMission()` is therefore statically present but stock-game-unreachable on the established producer path. Its use of `delivery.ship` as an `@NATIONALITY` argument, followed by the shared positive-value `SF_Rumoured` ship-index postlude, is not evidence of a reachable out-of-bounds access in normal play. No confirmed OOB is established.

This closes B1 as a **stock-game producer/reachability dependency** for both Package 3D Tavern and Package 3E Governor, because both call the same helper implementation. It does **not** establish a valid field contract for a record manufactured by a save editor, mod, memory patch or other nonstandard source. For such records, `delivery.ship` remains unknown; do not invent a nation-index or ship-index contract.

## 2. Distinguish `Mission` from `DeliveryMission`

- `SpawnDeliveryMission()` creates a ship and calls `AddMission(shipIndex, BMT_Delivery, startTown, missionType)`. It fills the created ship and returns a `g_missions` index; it does not allocate or populate an entry in `g_deliveryMissions`. See [upstream DeliveryMissions.cpp, lines 67–90](https://github.com/Pannoniae/pirates/blob/cf50b1ac9003b4e1660f061cb8e7bd763b317902/src/quest/DeliveryMissions.cpp#L67-L90).
- The monthly invasion path calls `SpawnDeliveryMission(..., MT_NationAttacksTown)`, then `MarkDeliveryMissionShip()`. That helper writes `g_missions[missionIndex].city` and changes flags on the ship referenced by `g_missions[missionIndex].ship`; neither operation writes `g_deliveryMissions`. See [MonthlyUpdate.cpp, lines 33–38](https://github.com/Pannoniae/pirates/blob/cf50b1ac9003b4e1660f061cb8e7bd763b317902/src/game/MonthlyUpdate.cpp#L33-L38) and [lines 83–88](https://github.com/Pannoniae/pirates/blob/cf50b1ac9003b4e1660f061cb8e7bd763b317902/src/game/MonthlyUpdate.cpp#L83-L88).
- `LaunchDeliveryShip(DeliveryMission&, ...)` is a different path. It creates a `Mission`, then stores that mission's `ship` index into the already-existing `DeliveryMission::ship`. Its callers cover selected delivery descriptions (immigrants, amnesty proposal, troops and new governor); the `MT_NationAttacksTown` case does not call it. See [Missions.cpp, lines 83–93](https://github.com/Pannoniae/pirates/blob/cf50b1ac9003b4e1660f061cb8e7bd763b317902/src/quest/Missions.cpp#L83-L93).

The current Arch baseline has the same relevant separation in [DeliveryMissions.cpp](https://github.com/knightofflamingsword-beep/pirates-archlinux/blob/e5c2cc66c9fa67a8c6df719efb137b207a1d45a5/src/quest/DeliveryMissions.cpp), [MonthlyUpdate.cpp](https://github.com/knightofflamingsword-beep/pirates-archlinux/blob/e5c2cc66c9fa67a8c6df719efb137b207a1d45a5/src/game/MonthlyUpdate.cpp) and [Missions.cpp](https://github.com/knightofflamingsword-beep/pirates-archlinux/blob/e5c2cc66c9fa67a8c6df719efb137b207a1d45a5/src/quest/Missions.cpp); the audit pinned the source baseline above.

## 3. Evidence about the stock `g_deliveryMissions` table

- New-game reset fills the entire `g_deliveryMissions` array with `0xFF`, so the initial `type`, `targetCity` and `ship` fields are `-1`. The `DeliveryMission` record is 12 bytes: three 16-bit fields followed by six reserved bytes. The whole array is serialized as raw data by `LoadOrSaveGameCore()`, including the `SV_LoadOld` path. See [GameTypes.h](https://github.com/Pannoniae/pirates/blob/cf50b1ac9003b4e1660f061cb8e7bd763b317902/src/game/GameTypes.h#L1153-L1161) and [SaveGame.cpp](https://github.com/Pannoniae/pirates/blob/cf50b1ac9003b4e1660f061cb8e7bd763b317902/src/game/SaveGame.cpp#L220-L236) / [lines 322–355](https://github.com/Pannoniae/pirates/blob/cf50b1ac9003b4e1660f061cb8e7bd763b317902/src/game/SaveGame.cpp#L322-L355).
- The upstream reverse-engineering lane note records that its scan of the original image's table addresses found no writes of an active `type` or `targetCity` in either examined compile, and explicitly states that `SpawnDeliveryMission()` fills `g_missions` only. See [checks/lanes/quest.md, lines 136–140](https://github.com/Pannoniae/pirates/blob/cf50b1ac9003b4e1660f061cb8e7bd763b317902/checks/lanes/quest.md#L136-L140).
- The scan script `build/scratch/u034_rawscan.py` is not present in the tracked upstream tree. The published result and corresponding source were inspected, but the original-image scan could not be independently rerun from the tracked repository. Treat it as recorded upstream reverse-engineering evidence, not as a reproducible test executed in this audit.
- The checked upstream tree contains no provenance-confirmed original save fixture with `MT_NationAttacksTown` in `g_deliveryMissions`. The seven-record oracle variant is synthetic and does not include this type; the save round-trip test accepts an external original-save path rather than shipping a fixture. See [variants.py](https://github.com/Pannoniae/pirates/blob/cf50b1ac9003b4e1660f061cb8e7bd763b317902/tools/oracle/variants.py#L22-L38) and [tests/logic/save.cpp](https://github.com/Pannoniae/pirates/blob/cf50b1ac9003b4e1660f061cb8e7bd763b317902/tests/logic/save.cpp#L1-L40).

## 4. Formatter branch and shared postlude

The source still contains this branch:

```cpp
case MT_NationAttacksTown:
    g_textFormatter.AppendText(
        "'I've heard the @NATIONALITY plan to capture the city of @CITYNAME.'\\n",
        delivery.ship, g_cityNames[target]);
    break;
```

After the switch, the helper interprets a positive `delivery.ship` as a ship-slot index and sets `SF_Rumoured`; see [Missions.cpp, lines 330–350](https://github.com/Pannoniae/pirates/blob/cf50b1ac9003b4e1660f061cb8e7bd763b317902/src/quest/Missions.cpp#L330-L350). For ordinary supported delivery records, `LaunchDeliveryShip()` stores a ship index there. For `MT_NationAttacksTown`, no stock producer creates the corresponding `DeliveryMission`; the apparently conflicting consumers are therefore not reached through the normal invasion flow. The helper's other supported branches remain live and may still create ships or change rumour flags.

## 5. Disposition

1. **Package 3D B1:** closed for the unmodified stock game path. Do not continue searching for a vanilla `MT_NationAttacksTown` `DeliveryMission` producer or fabricate an authentic-save fixture.
2. **Package 3E B1:** the same shared-helper reachability result applies. The Governor's separate active errand in `g_missions` must not be confused with `g_deliveryMissions`.
3. Preserve the existing branch's legacy behavior for any nonstandard loaded/edited state that may reach it, unless support for such states is separately decided. Do not substitute `targetStats.nation`, clamp the value, reinterpret it as a typed `ListIndex`, or alter the `SF_Rumoured` postlude based on an invented contract.
4. The helper remains side-effecting for other delivery types. Do not call it twice for formatting fallback; the accepted Package 3D/3E helper-ownership constraints remain in force.
5. No save schema, record layout, source, tests, assets or runtime behavior were changed.

**Evidence boundary:** source control flow and the recorded upstream original-image scan support the stock-game disposition. No authentic record sample was found for a modified save, and no runtime test, build, or game run was performed as part of this follow-up.
