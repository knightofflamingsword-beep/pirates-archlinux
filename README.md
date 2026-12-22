# Sid Meier's Pirates! — Arch Linux

A native x86-64 Linux rebuild of the 2004 Firaxis game, targeted specifically at Arch Linux. The game uses SDL3 for
windowing, input and audio, and DXVK Native for Direct3D 9 on Vulkan. It does not use Wine to run.

The original game data is not included. You need a legitimate GOG, Steam or retail installation of Sid Meier's
Pirates! and its `Assets/` directory.

## Build

Install the build dependencies:

```bash
sudo pacman -S --needed base-devel clang cmake ffmpeg flex bison git glslang ninja pkgconf python sdl3 spirv-headers vulkan-headers vulkan-icd-loader wine perl-json meson
```

Then build:

```bash
./build.sh
```

The executable is created at `build/linux/pirates64`. The first build prepares the Gamebryo source tree, builds
vkd3d-shader 2.2 and DXVK Native locally, then compiles the game. Later builds reuse those dependencies.

Arch's `vkd3d` package currently provides vkd3d-shader 2.1, while this port uses the 2.2 API. The build therefore
compiles the pinned 2.2 library under `build/` instead of trying to use an incompatible system version.

The `wine` package is needed only for Windows SDK headers and WIDL during compilation. The game itself is a native
Linux executable and does not launch through Wine. Install the Vulkan driver appropriate for your graphics card.

## Run

The game needs a writable working directory containing the original game's `Assets/` and `custom/` directories,
plus `pirates64_assets/` and `KeyMap_WASD.ini` from `dist/`. The original game data must remain in your own
installation; it is not redistributed here.

For example, from a directory containing those files:

```bash
/path/to/pirates-archlinux/build/linux/pirates64
```

You can also set `PIRATES_GAME_DIR` to that directory. Saves are stored under
`~/.local/share/pirates64/Documents` by default. Set `PIRATES64_DEBUG=1` to print game diagnostics to stderr.

See `dist/README.txt` for controls, settings and save locations, and `docs/features/gamepad.md` for controller
configuration.

## Localization

Language files are loaded as loose-file overlays from `localization/<tag>/`. The overlay is mounted ahead of the
original `Assets/` index, so a translated file replaces the matching game resource without modifying an FPK archive.
Files are placed at the locale root when the game requests a root-level resource; opening-movie subtitle files keep
their `lang0/` path.

The current Russian locale lives in `localization/ru/`. The GOG build requests external resources using the original
`_ENU` filenames. Name lists, the encyclopedia and credits are looked up at the locale root (for example,
`CityNames_ENU.txt`, `opedia_ENU.txt` and `Credits_ENU.txt`); opening-movie subtitles are read from `lang0/`.

All code-embedded translations are stored directly in the UTF-8 tab-separated
`localization/ru/strings.tsv` catalogue. The game loads this file at startup and builds its hash index in memory;
there is no compiled `.STR` file. Each row has a hexadecimal `hash`, an optional `source` phrase for context, a
`translation`, and a `hash_offset` into the adjacent `strings.hashes.bin` or `strings-dynamic.hashes.bin` file.
Those binary sidecars preserve the exact original bytes used for historical IDs; validation hashes the stored bytes
directly without any code-page conversion. The 1C entries whose original English phrase is unavailable have an
empty `source` field but keep their original hash and Russian translation. Edit the `translation` field to update a
translation. When changing a source phrase, update its stored hash bytes and hash too.

Validate the catalogue with:

```bash
python tools/localization/validate_string_catalog.py localization/ru/strings.tsv
```

The game loads the UTF-8 catalogue directly. Runtime strings, localization overlays and font glyph lookups use
Unicode; no single-byte text conversion or generated string-table binary is needed.

Build the four translated name lists against the locally extracted GOG files and the companion 1C assets:

```bash
python tools/localization/build_name_lists.py \
  --gog-unpacked /path/to/fpk/unpacked \
  --one-c-source /path/to/pirates-archlinux-rus/Assets/ALLFILES
```

The tool checks the GOG and 1C section layout and entry counts before writing the root-level game resources as
UTF-8. It produces `CityNames_ENU.txt`, `Location_Names_ENU.txt`, `ShipNames_ENU.txt` and
`PirateNames_ENU.txt`.

Build the Russian Pirateopedia and credits from the 1C source files with:

```bash
python tools/localization/build_long_text.py --one-c-source /path/to/pirates-archlinux-rus/Assets/ALLFILES
```

The tool writes `opedia_ENU.txt` and `Credits_ENU.txt` at the locale root as UTF-8 without a BOM. It normalizes
Ё/ё to Е/е for the supplied bitmap fonts and checks the article links and credits formatting directives.

The Russian locale includes the imported string-table corpus, all 636 token values, opening subtitles, the four
name lists, the Pirateopedia, credits and matching 1C Cyrillic bitmap font replacements.

## Project layout

- `src/`: reconstructed game source.
- `linux/`: Arch/Linux platform layer, native dependencies and compatibility layers.
- `third_party/`: source code used by the engine and other third-party code.
- `dist/`: Linux runtime assets and key map; no copyrighted game data.
