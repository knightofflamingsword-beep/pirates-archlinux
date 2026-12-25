# Formatter Package 3E — Governor: accepted audit

**Status:** accepted read-only audit; not implemented and not authorized for implementation.  
**Baseline:** `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`  
**Full report:** [docs/formatter-package-3e-governor-audit.md](../../docs/formatter-package-3e-governor-audit.md).

## Scope
- Governor.cpp / SpeakToLeader(cityIndex): exactly 83 operations, 45 SetText + 38 AppendText.
- Complete inventory O01–O83 and corrected local chain map C01–C13.
- Dynamic wars/treaties, pleased/offended events, helper-owned text, typed token contracts, gameplay invariants, buffer ownership, staged implementation discussion and G3E-01–G3E-35 proposed tests.
- No source, test, CMake, resource, localization or save changes; no build, test run or game runtime validation.

## Accepted findings
- Governor is a multi-branch state machine, not one linear dialog. Standalone messages, route/duel labels, wedding text and helper-owned output must not be collapsed into C01–C13.
- Corrected C12/C13 are the two mutually exclusive new diplomatic errand chains: O77/O78 + common O81/O82, or O79/O80 + common O81/O82. O75/O76 are separate messages about an already active mission.
- Pleased-event told tracks the last accepted event, not a global seen-key set. With limit 15, condition event > count - 15 inspects at most 14 candidates; offended limit 16 inspects at most 15 and has no dedupe.
- B1: the shared helper branch is stock-game-unreachable: invasion creates a Mission in g_missions, not a DeliveryMission in g_deliveryMissions. For external edited/modded records, ship semantics remain unknown; preserve the original branch defensively. [Provenance follow-up](../../docs/deliverymission-provenance-audit.md).
- B2–B4 and B6–B13 remain explicit constraints: FormatUtf8 does not publish g_strBuffer; raw strcat and AppendText are interleaved; helper ownership differs; hooks run per legacy fragment; strict typed/name validation needs whole-chain fallback; side-effecting helpers must not be called twice.
- daughterBeauty is initialized with rand()%3, saved as raw city data, but LE_PlayerMarried uses & 3. Preserve exactly; a 3 result is a possible invalid index for out-of-range loaded data, not proof of a normal-play occurrence.
- B14: O75/O76 are conditional SetText replacements, but the consumer block is unconditional for an active mission. With another detailedType the existing buffer (helper text or previous chain P) reaches WordWrap/ShowGovernorBox. ShowMessageBox saves and restores g_strBuffer. Never clear or skip the consumer to “fix” it.
- DescribeNearbyDeliveryMission, CreateMendozaQuest and ReceiveGiftFromDaughter have side effects or interaction; keep their owner chains legacy until a one-shot cached-result/pure replay boundary exists. DescribeLogEvent may be considered with event selection snapshotted.

## Remaining work
- Package 3D B1 is resolved for the unmodified stock-game path; external edited/modded records remain outside the established contract.
- Two residual Package 3 operations remain: TradeScreen “Your fleet is full” and Shipwright refusal.
- Proposed G3E-01–G3E-35 have not been implemented or run.
- Package 3E acceptance closes this audit only; project-wide analysis and implementation gates remain open.
