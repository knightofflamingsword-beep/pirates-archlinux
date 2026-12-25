# Formatter Package 3D — Tavern audit digest

**Status:** read-only audit accepted with one explicit unresolved persisted-data dependency (B1). Not implementation-ready.  
**Baseline:** `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`  
**Scope:** `src/town/Tavern.cpp::VisitTavern`, all 84 direct formatter operations.

## Canonical evidence

Full report: [docs/formatter-package-3d-tavern-audit.md](../../docs/formatter-package-3d-tavern-audit.md).

## Confirmed inventory and scope

- Exactly 84 direct formatter operations: 55 `SetText` and 29 `AppendText`.
- Audit traces dialogue/state-machine paths, branch choices, buffer ownership, wrapping/publication boundaries, helper producers, name/token types, gameplay side effects and RNG constraints.
- Cross-procedure chains include `EventLog.cpp::DescribeLogEvent()`, `Missions.cpp::DescribeNearbyDeliveryMission()`, `TownGossip.cpp::CommentAboutDaughterOrUpgradeOrGoods()` and `Missions.cpp::CreateRaymondoQuest()`.
- Helper behavior is not interchangeable: delivery helper appends and may spawn a ship; gossip helper can replace the bartender prefix; Raymondo helper owns a new chain and updates mission/quest state.
- `DuelOptions` strings are owning copies. Route labels are already formatted at the consumer boundary.
- Proposed production-linked test matrix contains 37 scenarios plus harness requirements. No test, game run or visual parity check was executed by this audit.

## B1 — persisted `DeliveryMission::ship` for `MT_NationAttacksTown`

The earlier categorical claim that the field is a ship-slot index in this branch was withdrawn.

- `SpawnDeliveryMission()` creates a separate `Mission`; it does not populate `g_deliveryMissions`.
- `MarkDeliveryMissionShip()` modifies `g_missions` and the ship referenced by its `Mission::ship`.
- `LaunchDeliveryShip()` assigns `delivery.ship` from a separate `Mission` ship index for selected pre-existing delivery types; the `MT_NationAttacksTown` gossip case does not call it.
- New-game initialization resets `g_deliveryMissions` to `0xFF`. Save/load serializes the entire array, including the `SV_LoadOld` path.
- No active source writer for `g_deliveryMissions.type/targetCity` was identified in the checked baseline. The historical producer and persisted meaning of `ship` for this type remain unknown.
- The formatter uses the value as `NATIONALITY` list index; the shared postlude uses positive values as `g_ships[]` indices. This is an unresolved contract conflict, **not a confirmed OOB**.

B1 can be closed only with the historical producer/authoritative legacy source or a provenance-confirmed compatible save containing this record, plus confirmation of the shared `SF_Rumoured` behavior. Do not invent a value domain, substitute `g_ships[delivery.ship].nation`, or silently change the postlude.

## Remaining work and gate

Other helper-interface, fallback, name provenance, range, hook, buffer-publication and route-label lifetime questions remain documented in the full report. No implementation brief is included. Package 3E, the 35 residual operations and cross-package closure remain outstanding. The project owner must explicitly accept the complete consolidated analysis before implementation.
