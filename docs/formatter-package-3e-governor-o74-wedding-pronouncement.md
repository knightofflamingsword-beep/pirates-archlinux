# Governor O74 — wedding pronouncement UTF-8 migration

## Scope

- Repository: `knightofflamingsword-beep/pirates-archlinux`
- Implementation baseline: `ebd8bb9767d6d44934faae91ae3205a4ab5ef91b`
- Operation: O74 only — `I now pronounce you man and wife - you may kiss the bride.`
- Owner: accepted-proposal branch in `SpeakToLeader`.

## Behavior preserved

The existing Russian catalogue entry (`983412C5`) already contains the translated sentence: `'Объявляю вас мужем и женой - можете поцеловать невесту.'`

Russian, non-Pirate-Day Modern builds now stage it with `TownUtf8Chain::SetLiteral`, run the original `WordWrap(40, 0)` as part of the chain, and publish before the wedding scene. Other Modern locales, Russian Pirate Day, and Matching retain the original SetText/WordWrap route.

The fallback callback contains only the original SetText; the adapter replays the original WordWrap. `g_sceneEndsBoxWait`, `PlayWeddingScene`, music, marriage flags, romance progress, city flags, and EventLog remain outside formatter fallback and in their original order. O72/O73 and the rejected-proposal branch are untouched.

## Tests

The production-linked Governor harness tests the helper with the real Russian catalogue and production WordWrap at width 40. Four CTest cases cover Russian UTF-8, non-Russian legacy, Pirate-Day legacy, and injected atomic fallback. A source contract verifies the call remains in the accepted-marriage branch before the unchanged wedding/gameplay sequence.

The harness directly invokes the production text owner rather than driving the entire interactive proposal scene; it does not claim visual or complete wedding-scene parity.

## Merge status

Merged in PR #184 at e68994d1376f625600dd71e1717c3870877b9171. Final workflow #52476452977 passed Python and Linux/Arch jobs. O74 is included in the current Governor ledger.
