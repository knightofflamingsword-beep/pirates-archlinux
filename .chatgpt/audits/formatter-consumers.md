# Audit digest — formatter consumer migration packages

**Current formatter migration baseline:** e5c2cc66c9fa67a8c6df719efb137b207a1d45a5.  
**Historical master inventory:** 325 raw Package 3 operations across seven town source files.

## Canonical reports
- [Package 1 inventory](../../docs/formatter-package-1-inventory.md).
- [Package 3 inventory](../../docs/formatter-package-3-inventory.md).
- [Formatter compatibility audit](../../docs/formatter-compatibility-audit.md).
- [Formatter migration roadmap](../../docs/formatter-migration-roadmap.md).
- [TownGossip detailed audit](../../docs/formatter-package-3c-towngossip-audit.md).
- [TownLeaders accepted audit note](formatter-package-3c-townleaders.md).
- [Package 3C cross-cutting dependencies and test plan](formatter-package-3c-cross-cutting.md).
- [Package 3D Tavern accepted audit](formatter-package-3d-tavern.md).
- [Package 3D full report](../../docs/formatter-package-3d-tavern-audit.md).

## Completed consumer work

| Work | Scope | Status |
|---|---:|---|
| Formatter Package 1 | 159 sites; 146 migrated, 13 legacy/frozen | Merged through PRs #115 and #119 |
| Formatter Package 2 | 209 active migrations; three exclusions | Merged through PRs #123 and #124 |
| Package 3A — TradeScreen + Shipwright labels/prompts | 35 operations | Merged in PR #133 |
| Package 3B — TownMenu::VisitTown | 20 operations | Merged in PR #131 |
| Package 4A — IntroScene narrative captions | Six captions | Merged in PR #132; not the full engine-heavy IntroScene.cpp |

PR #131, #132 and #133 are already reflected in current main baseline e5c2cc66c9fa67a8c6df719efb137b207a1d45a5.

## Package 3 master inventory and accepted analyses

The original Package 3 inventory contains 325 raw calls: 200 SetText and 125 AppendText. PRs #131 and #133 migrated 55; 270 raw inventory calls remain. The residual count is an inventory total, not a count of confirmed migration candidates.

| Area | Raw operations | Analysis | Implementation |
|---|---:|---|---|
| 3A TradeScreen + Shipwright | 35 | Complete | Merged #133 |
| 3B TownMenu::VisitTown | 20 | Complete | Merged #131 |
| 3C TownLeaders | 58 | Accepted | Not implemented |
| 3C TownGossip | 10 | Accepted | Not implemented |
| 3D Tavern | 84 | Accepted read-only audit; B1 persisted-data contract unresolved | Not started |
| 3E Governor | 83 | Pending | Not started |
| Separate residuals | 35 | Pending disposition | Not started |

TownLeaders groups: TL-A 17, TL-B 21, TL-C 20. All 58 are candidates, including four literal-only calls at lines 173, 175, 322 and 452 through FormatUtf8Literal.

TownGossip has 10 raw operations across two helpers and 87 applicable catalogue keys: 86 preserve source placeholder order and one benign reorder exists at 306D04D1. D17701D0 is an order-preserving branch-B control. Its FEMALE CITYNAME index 1 is the starting/observed city; MALE CITYNAME index 2 is the destination. Runtime FormatUtf8 index resolution must be distinguished from static catalogue-contract validation.

The accepted cross-cutting Package 3C record maps the nine refusal literals to TownLeaders, TownMenu::VisitMerchant, Shipwright and Tavern; records token producer/consumer dependencies and current formatter/rendering boundaries; and defines proposed production-linked L1–L7, M1–M5 and W1 scenarios. It does not reopen the accepted TownLeaders/TownGossip operation audits or authorize implementation. Producer-specific TOP10 domains, any still-unproven UPGRADE alignment, scene-helper harness linkage, the Shipwright non-Headless test setup, and Russian catalogue intent remain explicitly open.

## Separate residual groups — all pending disposition

- TownMenu::VisitMerchant: 3.
- TownMenu::DivideLoot: 20.
- TradeScreen prize-ship panel: 10.
- Separate TradeScreen “Your fleet is full” message: 1.
- Shipwright refusal: 1.

Do not fold these into 3C/3D/3E by assumption. Do not mark them permanently excluded merely because they were separated in the initial inventory.

## Mandatory implementation gate

Package 3C analytical acceptance does not close the whole Package 3 analysis. Tavern, Governor and the 35 residuals must be analyzed and the complete cross-package plan reviewed before the owner can authorize implementation. No proposed package or test matrix is implementation permission.


### Package 3D — Tavern accepted audit

The 84-operation `VisitTavern` audit is accepted at baseline `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`. See [full report](../../docs/formatter-package-3d-tavern-audit.md) and [digest](formatter-package-3d-tavern.md). B1 remains unresolved: historical contract of `DeliveryMission::ship` for a persisted `MT_NationAttacksTown` record is not established; the earlier OOB claim was withdrawn. Proposed test cases are not executed. The audit does not authorize implementation.
