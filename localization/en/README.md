# English localization source assets

This directory contains the original English resources selected from the GOG game data in the companion `knightofflamingsword-beep/fpk` repository.

## Included resources

- All 11 files from the original `unpacked/lang0/`: city, location, ship and pirate names; credits; Pirateopedia; both opening subtitle files; keyboard layouts; and the original `str_enc.str` string table.
- The original `Pak1/text.ini` token definitions.
- All seven original bitmap-font pairs (`.fnt` descriptors and matching atlas textures): Capt Kidd 30pt, Capt Kidd 48pt, newfont18_gold, newfontwithbuttons_150, signupfont_48pt, pirateshand and piratesxmenufontgold3.
- Original pause-menu background.
- Both original `compassframe_localized` texture variants (`.dds` and `.tga`).
- The default English Pirateopedia wind diagram (`pedia_diagram_wind.dds`).

The text resources are copied from the original FPK extraction. Binary resources are preserved byte-for-byte; their source archive and path can be found in the companion repository's `unpacked/index.tsv`.

`str_enc.str` is a structured binary string table, not a plain text file. It is kept intact as an original source resource; it is not treated as a replacement for the separate code-embedded string catalogue.

This is a source/reference directory, not a generated translation. Unrelated models, animations, world data, terrain data, audio configuration and non-English language variants are not copied.
