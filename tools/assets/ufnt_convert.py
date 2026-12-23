#!/usr/bin/env python3
"""Convert a legacy byte-oriented .fnt descriptor to a Unicode .ufnt descriptor.

The atlas image is not modified. For a new atlas, pass --texture-width/height
and a JSON --glyph-map containing any added scalar-to-metric records.
"""

from __future__ import annotations

import argparse
import json
import math
import struct
import sys
from pathlib import Path
from typing import Iterable


HEADER = struct.Struct("<4sHHIIIf")
LEGACY_HEADER = struct.Struct("<I")
LEGACY_DIMENSIONS = struct.Struct("<IIf")
GLYPH = struct.Struct("<6f")
UFNT_RECORD = struct.Struct("<I6f")
UFNT_VERSION = 1
MAX_GLYPHS = 8192
MAX_TEXTURE_DIMENSION = 16384


def parse_code_point(value: str) -> int:
    text = value.strip().upper()
    if text.startswith("U+"):
        return int(text[2:], 16)
    return int(text, 0)


def is_unicode_scalar(value: int) -> bool:
    return 0 <= value <= 0x10FFFF and not 0xD800 <= value <= 0xDFFF


def validate_glyphs(
    texture_width: int,
    texture_height: int,
    line_height: float,
    glyphs: Iterable[tuple[int, tuple[float, ...]]],
) -> list[tuple[int, tuple[float, ...]]]:
    records = list(glyphs)
    if not 1 <= texture_width <= MAX_TEXTURE_DIMENSION:
        raise ValueError(f"invalid texture width: {texture_width}")
    if not 1 <= texture_height <= MAX_TEXTURE_DIMENSION:
        raise ValueError(f"invalid texture height: {texture_height}")
    if not math.isfinite(line_height) or not 0 < line_height <= texture_height:
        raise ValueError(f"invalid line height: {line_height}")
    if not 2 <= len(records) <= MAX_GLYPHS:
        raise ValueError(f"invalid glyph count: {len(records)}")

    seen: set[int] = set()
    has_space = False
    has_fallback = False
    for code_point, metrics in records:
        if not is_unicode_scalar(code_point):
            raise ValueError(f"not a Unicode scalar: U+{code_point:04X}")
        if code_point in seen:
            raise ValueError(f"duplicate code point: U+{code_point:04X}")
        seen.add(code_point)
        if len(metrics) != 6 or not all(math.isfinite(value) for value in metrics):
            raise ValueError(f"invalid metrics for U+{code_point:04X}")
        u, v, glyph_width, u_width, baseline, overhang = metrics
        if (
            u < 0
            or v < 0
            or glyph_width <= 0
            or glyph_width > texture_width
            or u_width < 0
            or (code_point != 0x20 and u_width == 0)
            or u > 1
            or v >= 1
            or u_width > 1
            or u + u_width > 1.001
            or u + glyph_width / texture_width > 1.001
            or v + line_height / texture_height > 1.001
            or baseline < -line_height
            or baseline > line_height * 2
            or overhang < 0
        ):
            raise ValueError(f"metrics out of range for U+{code_point:04X}")
        has_space = has_space or code_point == 0x20
        has_fallback = has_fallback or code_point == 0x3F

    if not has_space:
        raise ValueError("the font must contain U+0020 SPACE")
    if not has_fallback:
        raise ValueError("the font must contain U+003F QUESTION MARK")
    return records


def convert(
    source: Path,
    destination: Path,
    encoding: str,
    glyph_map_path: Path | None = None,
    texture_width: int | None = None,
    texture_height: int | None = None,
    preserve_pixel_coordinates: bool = False,
) -> None:
    data = source.read_bytes()
    if len(data) < LEGACY_HEADER.size:
        raise ValueError("truncated .fnt header")

    (count,) = LEGACY_HEADER.unpack_from(data, 0)
    if count < 2 or count > MAX_GLYPHS:
        raise ValueError(f"invalid legacy glyph count: {count}")

    expected_size = 4 + count * 2 + LEGACY_DIMENSIONS.size + (count + 1) * GLYPH.size
    if len(data) != expected_size:
        raise ValueError(f"invalid .fnt size: expected {expected_size} bytes, got {len(data)}")

    chars_offset = 4
    chars = struct.unpack_from(f"<{count}H", data, chars_offset)
    dimensions_offset = chars_offset + count * 2
    source_width, source_height, line_height = LEGACY_DIMENSIONS.unpack_from(data, dimensions_offset)
    glyphs_offset = dimensions_offset + LEGACY_DIMENSIONS.size
    source_glyphs = [
        GLYPH.unpack_from(data, glyphs_offset + index * GLYPH.size)
        for index in range(count + 1)
    ]

    width = source_width if texture_width is None else texture_width
    height = source_height if texture_height is None else texture_height
    # The legacy format stores the final space glyph as an extra record after the character table.
    # SetAt() overwrites an earlier duplicate key, so the converter deliberately keeps the last record.
    mapped: dict[int, tuple[float, ...]] = {}
    scale_x = source_width / width if preserve_pixel_coordinates else 1.0
    scale_y = source_height / height if preserve_pixel_coordinates else 1.0
    for byte_value, source_metrics in zip(chars, source_glyphs[:-1]):
        if encoding == "cp1251" and byte_value <= 0xFF:
            try:
                character = bytes((byte_value,)).decode("cp1251", errors="strict")
            except UnicodeDecodeError:
                continue
            if len(character) != 1:
                continue
            code_point = ord(character)
        else:
            # Some .fnt files already contain real UTF-16 code points rather than legacy byte IDs.
            code_point = byte_value
        u, v, glyph_width, u_width, baseline, overhang = source_metrics
        metrics = (u * scale_x, v * scale_y, glyph_width, u_width * scale_x, baseline, overhang)
        mapped[code_point] = tuple(metrics)

    space = source_glyphs[-1]
    # The original game leaves these unused space-glyph fields uninitialized (0xCDCDCDCD in
    # the shipped descriptors). A space has no textured quad, so emit deterministic, valid metrics.
    mapped[0x20] = (
        0.0,
        0.0,
        space[2],
        0.0,
        0.0,
        0.0,
    )

    if glyph_map_path is not None:
        extra = json.loads(glyph_map_path.read_text(encoding="utf-8"))
        if not isinstance(extra, dict):
            raise ValueError("glyph map must be a JSON object")
        for key, raw_metrics in extra.items():
            code_point = parse_code_point(key)
            if not isinstance(raw_metrics, list) or len(raw_metrics) != 6:
                raise ValueError(f"glyph map entry {key!r} must contain six float metrics")
            try:
                mapped[code_point] = tuple(float(value) for value in raw_metrics)
            except (TypeError, ValueError) as error:
                raise ValueError(f"invalid metrics in glyph map entry {key!r}") from error

    records = sorted(mapped.items())
    records = validate_glyphs(width, height, line_height, records)

    result = bytearray(HEADER.size + len(records) * UFNT_RECORD.size)
    HEADER.pack_into(result, 0, b"UFNT", UFNT_VERSION, HEADER.size, len(records), width, height, line_height)
    offset = HEADER.size
    for code_point, metrics in records:
        UFNT_RECORD.pack_into(result, offset, code_point, *metrics)
        offset += UFNT_RECORD.size

    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(result)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="legacy .fnt descriptor")
    parser.add_argument("destination", type=Path, help="output .ufnt descriptor")
    parser.add_argument("--encoding", choices=("cp1251", "latin1"), default="cp1251")
    parser.add_argument("--glyph-map", type=Path, help="JSON object mapping U+XXXX keys to six float metrics")
    parser.add_argument("--texture-width", type=int, help="new atlas width, when the atlas image was regenerated")
    parser.add_argument("--texture-height", type=int, help="new atlas height, when the atlas image was regenerated")
    parser.add_argument(
        "--preserve-existing-pixel-coordinates",
        action="store_true",
        help="rescale old UV fractions when the new atlas keeps existing glyph pixels at the same pixel coordinates",
    )
    args = parser.parse_args()

    try:
        convert(
            args.source,
            args.destination,
            args.encoding,
            args.glyph_map,
            args.texture_width,
            args.texture_height,
            args.preserve_existing_pixel_coordinates,
        )
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"ufnt_convert: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
