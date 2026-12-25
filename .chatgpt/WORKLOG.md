# Project worklog

Chronological record of accepted, durable project knowledge. This is a milestone ledger, not a transcript; meaningful session details and corrections are in SESSION_LOG.md.

## 2026-12-25

### Formatter Package 3C — TownLeaders accepted
- Read-only audit accepted: 58 operations across TL-A / TL-B / TL-C groups (17 / 21 / 20).
- Four literal-only calls at TownLeaders.cpp lines 173, 175, 322 and 452 belong in the UTF-8 candidate set through FormatUtf8Literal.
- All 58 are migration candidates. Implementation has not started.
- Session-derived audit record: [formatter-package-3c-townleaders.md](audits/formatter-package-3c-townleaders.md).

### Formatter Package 3C — TownGossip accepted
- Read-only audit accepted: 10 raw operations across two helpers.
- Russian catalogue coverage: 87 applicable keys; 86 preserve source order; exactly one benign placeholder reorder exists, 306D04D1.
- D17701D0 is an order-preserving branch-B control. FEMALE CITYNAME index 1 is starting/observed city; MALE CITYNAME index 2 is destination city.
- FormatUtf8 placeholder resolution is index-based. Runtime acceptance of duplicated/missing valid placeholders differs from static catalogue-contract requirements.
- Proposed target town_gossip_utf8_check and CTest namespace game.formatter_package_3c.town_gossip.* are proposals, not implemented tests.
- Detailed report: [docs/formatter-package-3c-towngossip-audit.md](../docs/formatter-package-3c-towngossip-audit.md).

### Formatter consumer work merged
- PR #131 merged TownMenu::VisitTown, 20 operations; merge SHA 85e92e20597d7266fa0edb57574692ca4df85c02.
- PR #132 merged six IntroScene narrative captions; merge SHA a5cf424d6045f2dbe7f4e2105e65862afdd22f42.
- PR #133 merged TradeScreen / Shipwright Package 3A, 35 operations; main baseline e5c2cc66c9fa67a8c6df719efb137b207a1d45a5.

### Audit corpus and workspace consolidation
- Created a central audit register at [audits/INDEX.md](audits/INDEX.md), mapping the known historical and current audits to their canonical report paths, baselines, statuses and remaining scope.
- Added the standalone TownLeaders note because its accepted result previously existed only in session analysis and shared inventory context.
- Added an audit template and SESSION_LOG.md. Future material findings, corrections and accepted decisions must be recorded rather than left only in conversation history.
- Detailed long-form reports remain canonical under docs/ to avoid divergent duplicate copies.
- PR #134 remains the single documentation PR for this workstream. This update is Markdown-only and does not authorize implementation.
