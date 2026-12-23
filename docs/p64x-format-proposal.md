# P64X Save Format: Current State and Extension Proposal

**Status:** design proposal; no runtime format or save code is changed by this document.  
**Baseline inspected:** `main` at `7e8651b423462af28611be5e1a57615cc5bea9b3`.  
**Scope:** the modern Linux port's save-game core and its optional P64X extension.

## 1. Executive summary

P64X is already implemented in the repository. It is not a proposed format waiting to be created: `src/game/P64XSaveExtension.*` writes and reads an optional extension appended after the game's legacy save data. The extension currently carries extended city population, Iron Man metadata/state, and a versioned UTF-8 names payload.

The existing design deliberately keeps the original save-game core intact. The original game can read the legacy portion; data it does not understand is stored after that portion and is dropped if the original game later rewrites the save. The modern loader treats the extension as optional and keeps the legacy core usable when the extension is missing or damaged.

**Recommendation:** do not replace the legacy core or introduce a new top-level save container now. Treat the existing P64X chunk stream as the compatibility boundary. Before adding more persisted fields, document and test the current contract, then make narrowly scoped additive changes with explicit versioning inside each structured payload. A future P64X v2 should be considered only if a concrete requirement cannot be met safely by the current chunk model.

## 2. Current save-file layout

The save is written by `SaveGame()` in `src/game/SaveGame.cpp`.

### 2.1 Legacy core

The file begins with the legacy header consumed by the load menu:

1. 32-bit description byte length.
2. Description bytes.
3. 32-bit player X position.
4. 32-bit player Y position.
5. 32-bit `SAVE_FORMAT_MARKER`.
6. The serialized game state written by `LoadOrSaveGameCore()`.

The core continues to use the original game's field ordering and legacy representations. The modern port adapts selected structures where its in-memory representation has grown, rather than changing the on-disk legacy structure. For example, `SavedCityStats` preserves the original 32-byte city-stat record and stores the legacy byte-sized population level in that core record.

This is important for compatibility: the extension is not a replacement for the original save state.

### 2.2 P64X extension envelope

After the legacy core, `LoadOrSaveExtension()` writes:

- 32-bit magic `0x58343650` (the byte sequence `P64X` on the current little-endian target).
- Zero or more chunks.
- A terminating empty `TAG_END` chunk.

Each chunk has an 8-byte header followed by its payload:

| Field | Size | Meaning |
|---|---:|---|
| tag | 32 bits | Chunk identifier |
| size | 32 bits | Payload length in bytes |
| payload | `size` bytes | Chunk data |

The current writer emits the following chunks:

| Tag | Name | Purpose |
|---:|---|---|
| 1 | `TAG_CITY_POPULATION` | Extended city population values |
| 2 | `TAG_IRON_MAN` | Iron Man save name/state marker; only in Iron Man saves |
| 4 | `TAG_UTF8_NAMES` | Optional UTF-8 player, city and player-ship names |
| 3 | `TAG_IRON_MAN_FIGHT` | Iron Man fight state; only in Iron Man saves |
| 0 | `TAG_END` | Required zero-length terminator |

Therefore the current normal-save order is `1, 4, 0`; the Iron Man order is `1, 2, 4, 3, 0`. The fight chunk remains immediately before END because `PatchIronManFightInSave()` updates it using an EOF-relative offset.

The current implementation writes the tag and size using native 32-bit values. The supported runtime is x86-64 little-endian. The format should formally specify little-endian encoding before another architecture is supported; do not silently change existing bytes as part of an unrelated task.

## 3. UTF-8 names payload (tag 4)

The tag-4 payload is implemented by `Utf8NamesCodec` in `src/core/Utf8NamesCodec.*`.

Schema version 1 has:

- 16-bit schema version (`1`).
- 16-bit encoding identifier (`1`, UTF-8).
- 32-bit record count (`137`).
- 137 ordered records.
- 32-bit CRC-32/ISO-HDLC over all preceding payload bytes.

Each record contains:

- 16-bit field identifier.
- 16-bit reserved field, required to be zero.
- 32-bit index.
- 32-bit UTF-8 byte length.
- The UTF-8 bytes.

Field identifiers are:

- `1`: player name, index 0, one record.
- `2`: city names, indices 0–127, 128 records.
- `3`: player ship names, indices 0–7, 8 records.

Names are limited to 1024 bytes each; the complete payload is limited to 256 KiB. Invalid UTF-8, embedded NUL, a leading UTF-8 BOM, invalid record ordering, unexpected reserved values, invalid lengths, unsupported schema/encoding, trailing data and checksum mismatch are rejected. Decode builds a temporary result and only publishes it on complete success.

The schema deliberately preserves the exact UTF-8 byte sequence; it does not normalize Unicode.

## 4. Reader behavior and compatibility contract

The current P64X reader in `P64XSaveExtension::Read()`:

- Checks that the magic and each chunk header/payload fit within the remaining file.
- Dispatches recognized legacy chunks (tags 1–3) to the save-game layer immediately as each chunk is encountered; their effects are applied before the parser knows whether the remainder of the extension is structurally valid.
- Skips unknown chunks, allowing forward-compatible optional additions.
- Accepts old P64X extensions that do not contain tag 4.
- Rejects duplicate tag-4 chunks and invalid tag-4 payloads.
- Publishes decoded UTF-8 names only after a valid zero-sized END chunk. This atomic publication applies to tag 4 only.
- Distinguishes a missing extension, a complete extension, rejected UTF-8 names, and a structurally invalid extension.

**Partial application is part of the current behavior.** The callback for tags 1–3 mutates global game state immediately. If a later chunk header/payload is truncated, END is missing, or END is malformed, `Read()` returns `Invalid`, but already-applied tag-1/2/3 data remains in memory. The save-game integration still returns success for the legacy core and emits the diagnostic `Ignoring damaged P64X extension; the legacy save core remains loaded.` That diagnostic is imprecise: the parser does not roll back earlier legacy-chunk effects, so it has not necessarily ignored the entire extension.

Duplicate policy is also tag-specific:

- **Tag 4:** any second occurrence marks the UTF-8 names payload rejected. No tag-4 names are published, even if one occurrence was valid; legacy CP1251 names remain in use.
- **Tags 1–3:** the parser does not reject duplicates. It invokes the legacy handler for each occurrence in file order. Tag 1 is not generally last-wins. For each city, the handler clamps the value from the chunk to `CITY_BYTE_POPULATION_MAX` for the comparison, and applies the original 16-bit value only when the city's current population equals that clamped value. If an earlier tag-1 chunk raises a city's population above `CITY_BYTE_POPULATION_MAX`, a later tag-1 chunk cannot replace that value: its clamped comparison value is lower than the current population. In other cases, each occurrence is evaluated against the current city state, so the result is conditional rather than a blanket first-wins or last-wins rule. For tags 2 and 3, each correctly sized and valid occurrence replaces the corresponding state, so the last applicable chunk wins. Invalid-sized or invalid-content chunks may have no effect.

At the save-game integration layer, tag-4 failure falls back to names reconstructed from the legacy CP1251 fields. A malformed or absent extension does not invalidate the already loaded legacy game core, but malformed structure does not undo legacy chunks already applied.

Compatibility has an important limitation: the original game does not understand P64X data. It can load the legacy core, but if it saves the game again it creates a new file and drops the unknown extension. This is expected behavior, not round-trip preservation through the original executable.

The existing test suite includes production-linked extension integration tests in `tests/test_p64x_save_integration.py` and a legacy save oracle scenario in `tests/logic/save.cpp`.

## 5. Risks and gaps to address before extending the format

1. **No top-level P64X version or total extension length.** The current envelope is identified by magic and terminated by END. Tag 4 has its own schema version. This is adequate for the existing additive chunk model, but a future incompatible envelope change needs an explicit discriminator and migration plan.
2. **Native-endian envelope integers.** Current supported x86-64 output is little-endian, but the envelope implementation writes native integers. Specify little-endian in the format contract and add byte-level tests before porting to a big-endian target. Do not rewrite existing files.
3. **Unknown chunk policy is implicit.** Unknown chunks are skipped, but there is no formal required/optional flag. Future chunk definitions must state whether an older reader may safely ignore them.
4. **Duplicate handling is currently special-cased for tag 4.** Every new known tag needs an explicit duplicate policy (reject, first wins, or last wins); do not leave this accidental.
5. **Chunk ordering has observable constraints.** In particular, Iron Man fight data must remain the final data chunk before END while the EOF-relative patch mechanism exists. Any writer change must preserve this or replace the patch mechanism in a separate, tested change.
6. **Legacy core writes are not transactional.** The extension is appended after the core. A write failure can leave a partial save. A future reliability task may add temp-file + atomic-replace behavior, but it must account for the game's file API, overwrite semantics and Iron Man patching. Do not mix this with a format revision.
7. **The legacy core still contains fixed-width and codepage-bound fields.** New arbitrary UTF-8 text belongs in explicit extension fields; do not put UTF-8 bytes into legacy CP1251 buffers or alter legacy field widths.
8. **No preservation guarantee through the original game.** Document that editing/resaving with the original executable discards P64X-only data. Do not claim otherwise.

## 6. Recommended format evolution policy

### 6.1 Keep the current envelope for additive data

For new independent data, prefer a new tag with a self-describing payload. Do not modify the meaning or byte layout of tags 1–4. Keep existing tag IDs stable forever.

Every new tag specification must define:

- Tag ID and purpose.
- Whether it is optional or required for a particular feature.
- Payload byte order.
- Payload schema version and encoding, where applicable.
- Maximum payload and field sizes.
- Duplicate-tag behavior.
- Validation and checksum policy.
- Behavior when the tag is absent, malformed, duplicated or from an unsupported version.
- Whether older readers can safely skip it.
- Whether legacy fallback data exists.

Unknown optional chunks must remain skippable. A chunk required to interpret the save's core state must not be introduced as an optional extension that older readers silently ignore.

### 6.2 Version payloads independently

Continue the tag-4 pattern: structured payloads carry their own schema version and encoding identifier. Additive fields that can be ignored safely may be introduced in a new payload schema only with a documented reader policy.

Do not bump the whole P64X envelope version merely because one independent payload gains a new optional field.

### 6.3 When a P64X v2 is justified

A new envelope version should be considered only if a concrete requirement needs one or more of:

- A total extension length or explicit directory/index.
- A defined byte order and alignment contract that cannot be introduced compatibly.
- Required/optional chunk flags.
- A stronger whole-extension integrity/authentication model.
- A different termination or recovery model.

If that need arises, design v2 as a separate reader path. The reader should continue to recognize the current magic/layout as v1 and load it unchanged. Do not reinterpret existing bytes based on heuristics.

## 7. Data integrity and failure policy

The current tag-4 CRC detects accidental payload corruption; it is not cryptographic authentication. Do not describe it as protection against malicious modification.

For future payloads:

- Validate all lengths against both the enclosing chunk size and explicit per-field limits before allocation or copying.
- Use overflow-safe bounds checks.
- Decode into temporary objects and publish only after complete validation. For an extension-level all-or-nothing guarantee, stage every recognized chunk (not just tag 4) and apply them only after a valid END.
- Reject malformed required data without partially mutating game state. The current reader does not yet provide this guarantee for tags 1–3.
- For optional data, retain the legacy/default fallback and report a diagnostic.
- Define CRC coverage precisely (header plus records, excluding the stored checksum, as tag 4 currently does).
- Never silently truncate a value to fit a legacy field. If legacy fallback cannot represent a value, preserve the extension value and document what older game versions will display.

A failed optional extension should not corrupt or invalidate a valid legacy core. A failed core must not be presented as a successful load merely because the extension is valid.

## 8. Migration and recovery strategy

No bulk conversion of existing save files is needed for the current design.

- **Legacy save with no P64X:** load the legacy core; reconstruct UTF-8 name state from legacy CP1251 fields.
- **Existing P64X without tag 4:** load known legacy chunks; use legacy names.
- **P64X with valid tag 4:** load the legacy core and then use the validated UTF-8 names.
- **P64X with invalid/duplicate tag 4:** load the legacy core; ignore the tag-4 value and use legacy names; emit a diagnostic.
- **P64X with an unknown optional tag:** skip it and continue.
- **Truncated or structurally invalid P64X:** keep the valid legacy core and emit a diagnostic. Any valid tag-1/2/3 chunks encountered before the error have already been applied and are not rolled back; tag-4 names are not published unless a valid END was reached.
- **Save after loading an old file:** write the existing legacy core plus the current P64X chunks; no separate migration command is required.
- **Save opened and resaved by the original game:** P64X-only information is lost. This must be stated in user-facing compatibility notes.

For any future incompatible schema, keep the old decoder and add a new decoder. Do not overwrite or rewrite user save files merely by opening them. Migration should happen only when the user explicitly saves, and should write a complete new file safely.

## 9. Implementation plan

This proposal does not authorize implementation of a new format version. If the project proceeds, use these separate steps:

1. **Contract tests:** add byte-level fixtures for the current P64X envelope, exact chunk order, endianness, missing END, truncated headers/payloads, unknown tags, duplicate known tags, and old saves without tag 4.
2. **Documented tag registry:** add a small source-level or documentation registry for tag IDs and their duplicate/required/optional policies. Avoid an abstraction framework unless more tags make it necessary.
3. **Atomic save writing:** investigate and, if justified, implement temp-file writing and atomic replacement independently of format changes. Preserve Iron Man behavior and test interrupted writes.
4. **New payload only when needed:** add a new chunk with its own versioned codec, limits, validation and tests. Do not change tags 1–4.
5. **Envelope v2 only with a concrete requirement:** write a separate design and compatibility test matrix before implementation.

## 10. Required test matrix for future changes

| Scenario | Expected behavior |
|---|---|
| Original legacy save, no extension | Core loads; legacy names are reconstructed |
| Current P64X with tags 1, 4, END | Core and extended names load |
| Current Iron Man P64X with tags 1, 2, 4, 3, END | All known data loads; fight chunk remains immediately before END |
| Older P64X without tag 4 | Known legacy chunks load; legacy names remain authoritative |
| Unknown optional tag | Chunk is skipped; following known chunks still load |
| Duplicate tag 4 | UTF-8 names are rejected as a whole; legacy fallback is used |
| Invalid UTF-8 or checksum | Tag 4 is rejected; legacy fallback is used |
| Unsupported tag-4 schema/encoding | Tag 4 is rejected; legacy fallback is used |
| Truncated chunk header or payload after valid legacy chunks | Parser returns `Invalid`; valid legacy core remains loaded and earlier tag-1/2/3 effects remain applied; tag-4 names are not published |
| Missing or non-empty END after valid legacy chunks | Parser returns `Invalid`; earlier tag-1/2/3 effects remain applied; tag-4 names are not published |
| Duplicate tag 1 (two chunks; the first value raises a city above `CITY_BYTE_POPULATION_MAX`) | The first extended population value remains; the later chunk cannot replace it because the current value no longer matches the later chunk's clamped comparison value |
| Duplicate tag 2 or 3 | Each correctly sized and valid occurrence is processed in file order; the last applicable chunk wins |

| Excessive declared payload length | Rejected before unbounded allocation |
| Save after loading legacy data | Existing legacy layout plus current extension is written |
| Original game resaves a modern save | Legacy core remains usable; P64X-only data is lost |

## 11. Non-goals

This proposal does not:

- Change the current P64X bytes or tag-4 schema.
- Introduce P64X v2.
- Change the legacy save core, save marker, or original field ordering.
- Change CP1251 legacy fields or localization.
- Convert or rewrite existing save files.
- Add compression, encryption, authentication or cloud synchronization.
- Change save-slot naming or save-directory behavior.

## 12. Source files inspected

- `src/game/SaveGame.cpp` — legacy header/core and P64X integration.
- `src/game/P64XSaveExtension.h` / `.cpp` — chunk envelope and reader/writer.
- `src/core/Utf8NamesCodec.h` / `.cpp` — tag-4 schema v1 and validation.
- `src/game/Utf8Names.h` / `.cpp` — legacy-name reconciliation and UTF-8 state.
- `tests/test_p64x_save_integration.py` — production-linked P64X integration coverage.
- `tests/logic/save.cpp` — legacy save round-trip oracle scenario.
- `checks/claims/SaveGame.tsv` — original save-game symbol claims.
