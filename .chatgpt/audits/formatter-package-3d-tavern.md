# Formatter Package 3D — Tavern audit digest

**Status:** read-only audit accepted; B1 resolved for the unmodified stock-game path. Not implemented; project-wide implementation gate remains open.  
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

## B1 — `MT_NationAttacksTown` stock-game reachability resolved

- `SpawnDeliveryMission(..., MT_NationAttacksTown)` creates a `Mission` in `g_missions`; `MarkDeliveryMissionShip()` also updates that structure.
- The upstream original-image scan note reports no active `g_deliveryMissions.type/targetCity` writes in either examined compile. Its scratch script is not tracked, so this result could not be independently rerun.
- No provenance-confirmed original save with this `DeliveryMission` type was found. The branch is therefore stock-game-unreachable on the established producer path; OOB is not confirmed.
- Arbitrary editor/mod-created records remain outside the proven contract. Do not infer a nation or ship index or alter the branch/postlude by guess.
- Full follow-up: [DeliveryMission provenance audit](../../docs/deliverymission-provenance-audit.md).

`DescribeNearbyDeliveryMission()` remains side-effecting for other delivery types. Its one-shot helper/fallback constraint remains unchanged.

## Remaining work and gate

Other helper-interface, fallback, name provenance, range, hook, buffer-publication and route-label lifetime questions remain documented in the full report. No implementation brief is included. Package 3E's read-only audit is accepted; two separately scoped residual operations and final cross-package closure remain outstanding. The project owner must explicitly accept the complete consolidated analysis before implementation.
