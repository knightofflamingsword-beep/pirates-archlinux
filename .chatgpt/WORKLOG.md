# Project worklog

Chronological record of accepted, durable project knowledge. This is not a transcript of chats or private reasoning.

## 2026-12-25

### Formatter Package 3C — TownLeaders accepted

- Read-only audit accepted: 58 operations across TL-A / TL-B / TL-C groups.
- Four literal-only calls are included in the UTF-8 migration candidate set through \`FormatUtf8Literal\`.
- Audit status: accepted; implementation not started.
- Detailed findings are maintained in the formatter migration documentation.

### Formatter Package 3C — TownGossip accepted

- Read-only audit accepted: 10 raw operations across two helpers.
- Caller, buffer ownership, state mutation and semantic invariants documented.
- Russian catalogue coverage: 87 applicable keys; 86 preserve source order; exactly one benign placeholder reorder exists, \`306D04D1\`.
- \`D17701D0\` is an order-preserving branch-B control. Its FEMALE city placeholder is starting/observed city and its MALE city placeholder is destination city.
- Confirmed that production \`FormatUtf8\` resolves placeholders by explicit index. Runtime acceptance of duplicate/missing valid placeholders is different from static catalogue-contract requirements.
- Accepted test plan names \`town_gossip_utf8_check\` and CTest namespace \`game.formatter_package_3c.town_gossip.*\`; these are proposals, not implemented tests.
- Detailed report: [docs/formatter-package-3c-towngossip-audit.md](../docs/formatter-package-3c-towngossip-audit.md).

### Formatter documentation PR #134 updated

- Existing PR #134 remains the single documentation PR for the current formatter status workstream.
- Added the accepted TownGossip report and updated Package 3C statuses in the migration ledger, inventory, roadmap and testing baseline.
- The PR is documentation-only; it does not authorize implementation.
