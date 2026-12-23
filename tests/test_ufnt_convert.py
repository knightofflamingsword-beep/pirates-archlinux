from __future__ import annotations

import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/assets/ufnt_convert.py"
FNT_HEADER = struct.Struct("<I")
FNT_DIMENSIONS = struct.Struct("<IIf")
GLYPH = struct.Struct("<6f")
UFNT_HEADER = struct.Struct("<4sHHIIIf")
UFNT_GLYPH = struct.Struct("<I6f")


def make_legacy_font(path: Path) -> None:
    chars = [ord("?"), ord("A"), 0xC0, 0x8C, 0x8C, 0x98]
    glyphs = []
    for index, _char in enumerate(chars):
        glyphs.append((index / 100.0, 0.1, 5.0 + index, 0.02, 4.0, 0.0))
    # Legacy space entries intentionally have no UV width.
    glyphs.append((0.0, 0.0, 3.0, 0.0, 0.0, 0.0))
    data = bytearray()
    data += FNT_HEADER.pack(len(chars))
    data += struct.pack(f"<{len(chars)}H", *chars)
    data += FNT_DIMENSIONS.pack(128, 64, 16.0)
    for glyph in glyphs:
        data += GLYPH.pack(*glyph)
    path.write_bytes(data)


def read_ufnt(path: Path):
    data = path.read_bytes()
    magic, version, header_size, count, width, height, line_height = UFNT_HEADER.unpack_from(data)
    records = [
        UFNT_GLYPH.unpack_from(data, header_size + index * UFNT_GLYPH.size)
        for index in range(count)
    ]
    return magic, version, header_size, width, height, line_height, records, len(data)


class UfntConverterTests(unittest.TestCase):
    def run_converter(self, source: Path, destination: Path, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(source), str(destination), *args],
            capture_output=True,
            text=True,
            timeout=30,
        )

    def test_cp1251_conversion_maps_cyrillic_and_keeps_last_duplicate_glyph(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "legacy.fnt"
            destination = Path(temporary) / "converted.ufnt"
            make_legacy_font(source)

            result = self.run_converter(source, destination, "--encoding", "cp1251")
            self.assertEqual(result.returncode, 0, result.stderr)

            magic, version, header_size, width, height, line_height, records, size = read_ufnt(destination)
            self.assertEqual((magic, version, header_size), (b"UFNT", 1, 24))
            self.assertEqual((width, height, line_height), (128, 64, 16.0))
            self.assertEqual(size, 24 + len(records) * 28)
            glyphs = {record[0]: record[1:] for record in records}
            self.assertIn(0x0410, glyphs)  # CP1251 0xC0 is CYRILLIC CAPITAL LETTER A.
            self.assertIn(0x040C, glyphs)  # CP1251 0x8C maps to U+040C.
            self.assertEqual(glyphs[0x040C][2], 9.0)  # duplicate key uses the last legacy record
            self.assertIn(0x20, glyphs)
            self.assertEqual(glyphs[0x20][2], 3.0)
            self.assertNotIn(0x98, glyphs)  # undefined CP1251 byte is omitted
            self.assertIn(0x3F, glyphs)

    def test_latin1_conversion_and_explicit_new_glyph_metrics(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "legacy.fnt"
            destination = Path(temporary) / "converted.ufnt"
            glyph_map = Path(temporary) / "glyphs.json"
            make_legacy_font(source)
            glyph_map.write_text(
                json.dumps({"U+0401": [0.2, 0.2, 7.0, 0.05, 4.0, 0.0]}, ensure_ascii=False),
                encoding="utf-8",
            )

            result = self.run_converter(
                source,
                destination,
                "--encoding",
                "latin1",
                "--glyph-map",
                str(glyph_map),
                "--texture-width",
                "256",
                "--texture-height",
                "128",
                "--preserve-existing-pixel-coordinates",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            magic, version, _header_size, width, height, _line_height, records, _size = read_ufnt(destination)
            self.assertEqual((magic, version, width, height), (b"UFNT", 1, 256, 128))
            self.assertIn(0x0401, {record[0] for record in records})
            original_a = next(record for record in records if record[0] == 0x41)
            self.assertAlmostEqual(original_a[1], 0.005)  # source u=0.01, resized by 128/256
            self.assertAlmostEqual(original_a[2], 0.05)   # source v=0.1, resized by 64/128

    def test_converter_rejects_missing_question_mark_fallback(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "legacy.fnt"
            destination = Path(temporary) / "converted.ufnt"
            make_legacy_font(source)
            data = bytearray(source.read_bytes())
            # Replace the first character ID ('?') with '!' to remove the required fallback.
            struct.pack_into("<H", data, 4, ord("!"))
            source.write_bytes(data)

            result = self.run_converter(source, destination, "--encoding", "cp1251")
            self.assertEqual(result.returncode, 1)
            self.assertIn("U+003F", result.stderr)
            self.assertFalse(destination.exists())


if __name__ == "__main__":
    unittest.main()
