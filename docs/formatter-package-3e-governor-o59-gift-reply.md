# Governor O59 — standalone jewelry-gift reply UTF-8 migration

## Scope

- Repository: `knightofflamingsword-beep/pirates-archlinux`
- Implementation baseline: `ebd8bb9767d6d44934faae91ae3205a4ab5ef91b`
- Audit baseline: `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`
- Operation: O59 only — the separate `Oh my goodness, you shouldn't...` reply after the player gives jewelry.
- Production owner: `ShowGovernorJewelryRequest(CityStats&, City&)`.

## Behavior and ownership

O59 is a second, standalone message, not a continuation of the O53–O58 request chain. The migration uses `TownUtf8Chain::SetLiteral` and publishes at the original SetText position. It intentionally adds no WordWrap: the original O59 path did not wrap this reply.

The formatter literal API resolves the existing Russian catalogue entry for the O59 source hash `45B8E87E` and publishes its UTF-8 translation (`О, мой Бог, не надо.\nНу, что ж. Я разбит!\n`). The earlier audit assumption that no O59 translation row existed was incorrect: the hash is present in `localization/ru/strings.tsv`. This PR uses that existing text and does not modify localization data.

The fallback callback contains only the original `SetText(s_governorJewelryThanks)`. Jewelry inventory consumption, romance/favor/score updates, animation, second message box and sound cleanup remain outside formatting fallback and retain their original order.

Russian, non-Pirate-Day Modern is the UTF-8 path. Other Modern locales and Russian Pirate Day remain on the original formatter path. Matching remains unchanged.

## Tests

The existing production-linked Governor harness invokes the real `ShowGovernorJewelryRequest` and captures both message-box boundaries. Four new CTest scenarios cover Russian UTF-8 source fallback, non-Russian legacy, Pirate-Day legacy and an injected O59-only failure. They assert the second-box text, exactly-once gift state and fallback count. A separate source contract protects the O59 owner boundary and confirms there is no added wrapping.

The headless harness does not claim interactive visual parity.

## Merge status

Merged in PR #183 at 2d9573d3e38d7bbd10e01c449c40f4f803763296. Final workflow #52474873788 passed Python and Linux/Arch jobs. O59 is included in the current Governor ledger.
