# Governor C05 Letter of Marque — implementation record

**Merged PR:** [#137 — Formatter Package 3E-A](https://github.com/knightofflamingsword-beep/pirates-archlinux/pull/137)  
**Merge commit:** `4c3905f906b0c73ca490ceb630c9eb8de5a5d5aa`  
**Validated head:** `8645704c85aaabe1b3679c69b69648de5179e1a2`  
**Production file:** `src/town/Governor.cpp`  
**Audit baseline:** `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`  
**Scope:** C05 only; O29–O31 (three original formatter operations).

## Implementation

- **O29 — base Letter of Marque statement:** stages the original ASCII literal through `TownUtf8Chain::SetLiteral`.
- **O30 — negative-favor pardon offer:** stages typed `Number` and `NATIONALITY` `ListIndex` arguments through `AppendTokens`.
- **O31 — positive-favor purchase offer:** stages typed `Number` through `AppendTokens`.
- The Modern chain publishes as a complete message. Non-Russian locales and any failed UTF-8 chain replay the original legacy `SetText` / `AppendText` operations as a complete sequence.
- The original cost calculation, disfavor pricing, favor reduction, zero clamp, maximum-cost clamp, apprentice handling, raw trailing newline (including zero-cost offers), animation selection, affordability check, choices and gameplay effects retain their original order.
- Formatting callbacks contain only the original formatter operations; they do not own or repeat gameplay side effects.
- No localization resources, other Governor chains, save formats, font/assets, formatter-core semantics or global string semantics were changed.

## Production-linked test coverage

PR #137 extends the existing Package 3C native formatter harness to compile the real `Governor.cpp`, with the production formatter, Russian resources and production `WordWrap`. Six CTest scenarios cover:

1. Negative favor: typed `Number` and `NATIONALITY`, including the pardon choice text.
2. Positive favor with a nonzero price.
3. Zero cost: purchase sentence omitted while the raw trailing newline is preserved.
4. Maximum-cost clamp.
5. Injected UTF-8 failure: complete legacy formatter replay and unchanged gameplay state.
6. Non-Russian language: original legacy formatter route without a UTF-8 fallback diagnostic.

The suite uses the repository's real Russian `text.ini` and `strings.tsv`; no catalogue rows were added.

## Validation

CI [#846](https://github.com/knightofflamingsword-beep/pirates-archlinux/actions/runs/52127972375) for validated head `8645704c85aaabe1b3679c69b69648de5179e1a2` passed Python/tool, localization and Russian-catalogue validation, Linux/Arch build, **116/116 native CTest tests**, and package build.

## Exact operation accounting at current main

| Inventory range | Current disposition | Count |
|---|---|---:|
| O01–O28 | Legacy retained | 28 |
| O29–O31 (C05) | Migrated by PR #137 | 3 |
| O32–O33 (C06) | Migrated by PR #138 | 2 |
| O34–O83 | Legacy retained | 50 |
| **Total** | **5 migrated; 78 legacy-retained** | **83** |

The five migrated operations are bounded to C05 and C06. The other 78 operations remain outside these PRs; this record does not authorize further Governor migration.
