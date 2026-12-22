import csv
import tempfile
import unittest
from pathlib import Path

from validate_string_catalog import (
    parse_hash,
    read_bitmap_font_glyphs,
    source_hash,
    validate_catalogue,
    validate_font_coverage,
    validate_runtime_text_ini,
    validate_utf8_resources,
)


ROOT = Path(__file__).resolve().parents[2]
HEADER = ("hash", "source", "translation")


def write_catalogue(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=HEADER, delimiter="\t", lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)


def write_font(path: Path, code_points: set[int]) -> None:
    data = len(code_points).to_bytes(4, "little")
    data += b"".join(code.to_bytes(2, "little") for code in sorted(code_points))
    path.write_bytes(data)


def make_row(source: str = "", translation: str = "Перевод") -> dict[str, str]:
    return {
        "hash": f"{source_hash(source):08X}" if source else "00000001",
        "source": source,
        "translation": translation,
    }


class Utf8LocalizationTests(unittest.TestCase):
    def test_hash_matches_runtime_signed_utf8_bytes(self):
        self.assertEqual(source_hash("Café"), 0x04F34436)
        self.assertEqual(source_hash("Привет"), 0xE5C4FCE2)

    def test_parse_hash_accepts_plain_and_prefixed_hex_values(self):
        self.assertEqual(parse_hash("9E7D3959", 1), 0x9E7D3959)
        self.assertEqual(parse_hash("0x9e7d3959", 1), 0x9E7D3959)

    def test_rejects_malformed_hash(self):
        for value in ("", "123456789", "not-hex", "1_0", "+1", "-1"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "invalid hash"):
                parse_hash(value, 7)

    def test_catalogue_hashes_known_unicode_sources_as_utf8(self):
        with tempfile.TemporaryDirectory() as temporary:
            catalogue = Path(temporary) / "strings.tsv"
            write_catalogue(catalogue, [make_row("Café", "Кафе")])
            self.assertEqual(validate_catalogue(catalogue), 1)

    def test_catalogue_rejects_wrong_utf8_source_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            catalogue = Path(temporary) / "strings.tsv"
            catalogue.write_text(
                "hash\tsource\ttranslation\n00000001\tHello\tПривет\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "UTF-8 source hashes"):
                validate_catalogue(catalogue)

    def test_catalogue_rejects_legacy_source_encoding_column(self):
        with tempfile.TemporaryDirectory() as temporary:
            catalogue = Path(temporary) / "strings.tsv"
            catalogue.write_text(
                "hash\tsource\ttranslation\tsource_encoding\n"
                "00000001\tHello\tПривет\tcp1252\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "source_encoding is obsolete"):
                validate_catalogue(catalogue)

    def test_catalogue_preserves_runtime_placeholders(self):
        with tempfile.TemporaryDirectory() as temporary:
            catalogue = Path(temporary) / "strings.tsv"
            write_catalogue(
                catalogue,
                [make_row("Hello @PLAYER0: @NUM0", "Привет, @PLAYER0: @NUM0")],
            )
            self.assertEqual(validate_catalogue(catalogue), 1)

    def test_catalogue_allows_reordered_runtime_placeholders(self):
        with tempfile.TemporaryDirectory() as temporary:
            catalogue = Path(temporary) / "strings.tsv"
            source = "We're @__NUM0 days out of @CITYNAME__FEMALE0."
            translation = "До @CITYNAME__FEMALE0 осталось @__NUM0 дней."
            write_catalogue(catalogue, [make_row(source, translation)])
            self.assertEqual(validate_catalogue(catalogue), 1)

    def test_catalogue_rejects_changed_placeholders_and_gender_markers(self):
        cases = (
            ("Hello @PLAYER0", "Привет @PLAYER1"),
            ("Ship '@SHIPNAME__MALE0'", "Корабль «@SHIPNAME__FEMALE0»"),
            ("@__NUM0 items", "Нет предметов"),
        )
        for source, translation in cases:
            with self.subTest(source=source), tempfile.TemporaryDirectory() as temporary:
                catalogue = Path(temporary) / "strings.tsv"
                write_catalogue(catalogue, [make_row(source, translation)])
                with self.assertRaisesRegex(ValueError, "placeholder mismatch"):
                    validate_catalogue(catalogue)

    def test_runtime_text_ini_is_checked_as_utf8(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            catalogue = root / "catalogue.tsv"
            with catalogue.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(
                    stream,
                    fieldnames=("resource", "key", "source", "translation"),
                    delimiter="\t",
                    lineterminator="\n",
                )
                writer.writeheader()
                writer.writerow({
                    "resource": "text.ini",
                    "key": "SHIPTYPE:0",
                    "source": "War Canoe",
                    "translation": "Боевое каноэ",
                })
            runtime = root / "text.ini"
            runtime.write_text(
                "[SHIPTYPE]\nType = __VAR\nValue = Боевое каноэ\n",
                encoding="utf-8",
            )
            self.assertEqual(validate_runtime_text_ini(catalogue, runtime), 1)
            runtime.write_text(
                "[SHIPTYPE]\nType = __VAR\nValue = Боевая каноэ\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "differs from catalogue"):
                validate_runtime_text_ini(catalogue, runtime)

    def test_runtime_text_ini_rejects_non_utf8_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            catalogue = root / "catalogue.tsv"
            catalogue.write_text(
                "resource\tkey\ttranslation\ntext.ini\tSHIPTYPE:0\tБоевое каноэ\n",
                encoding="utf-8",
            )
            runtime = root / "text.ini"
            runtime.write_bytes(b"[SHIPTYPE]\nValue = \xFF\n")
            with self.assertRaises(UnicodeDecodeError):
                validate_runtime_text_ini(catalogue, runtime)

    def test_bitmap_font_glyph_table_contains_unicode_code_points(self):
        with tempfile.TemporaryDirectory() as temporary:
            font = Path(temporary) / "test.fnt"
            code_points = {ord("A"), ord("Б"), ord("«"), ord("»")}
            write_font(font, code_points)
            self.assertEqual(read_bitmap_font_glyphs(font), code_points)

    def test_font_coverage_accepts_supported_unicode_translation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            catalogue = root / "strings.tsv"
            font = root / "test.fnt"
            translation = "Боевое каноэ «Победа»"
            write_catalogue(catalogue, [make_row("War Canoe", translation)])
            write_font(font, {ord(character) for character in translation})
            self.assertEqual(validate_font_coverage([catalogue], [font]), 1)

    def test_font_coverage_maps_dotted_yo_to_existing_unicode_glyphs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            catalogue = root / "strings.tsv"
            font = root / "test.fnt"
            translation = "Ёжик и ёлка"
            write_catalogue(catalogue, [make_row("Hedgehog", translation)])
            write_font(font, {ord(character) for character in "Ежик и елка"})
            self.assertEqual(validate_font_coverage([catalogue], [font]), 1)

    def test_font_coverage_rejects_missing_unicode_glyph(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            catalogue = root / "strings.tsv"
            font = root / "test.fnt"
            translation = "Корабль №1"
            write_catalogue(catalogue, [make_row("Ship 1", translation)])
            write_font(font, {ord(character) for character in translation if character != "№"})
            with self.assertRaisesRegex(ValueError, r"U\+2116"):
                validate_font_coverage([catalogue], [font])

    def test_font_coverage_uses_intersection_of_all_fonts(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            catalogue = root / "strings.tsv"
            first = root / "first.fnt"
            second = root / "second.fnt"
            write_catalogue(catalogue, [make_row("Test", "Тест")])
            glyphs = {ord(character) for character in "Тест"}
            write_font(first, glyphs)
            write_font(second, glyphs - {ord("Т")})
            with self.assertRaisesRegex(ValueError, "missing from one or more Russian bitmap fonts"):
                validate_font_coverage([catalogue], [first, second])

    def test_resource_directory_requires_utf8_without_bom(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            nested = root / "lang0"
            nested.mkdir()
            (root / "text.ini").write_text("[SHIP]\nValue = Корабль\n", encoding="utf-8")
            (nested / "intro.txt").write_text("Ёжик\n", encoding="utf-8")
            (root / "font.fnt").write_bytes(b"\x00\x01\x02")
            self.assertEqual(validate_utf8_resources(root), 2)
            (nested / "intro.txt").write_bytes(b"\xef\xbb\xbfHello")
            with self.assertRaisesRegex(ValueError, "BOM"):
                validate_utf8_resources(root)
            (nested / "intro.txt").write_bytes(b"Hello \xff")
            with self.assertRaisesRegex(ValueError, "not valid UTF-8"):
                validate_utf8_resources(root)

    def test_current_main_menu_block_has_a_real_russian_translation(self):
        with (ROOT / "localization" / "ru" / "strings.tsv").open(
            "r", encoding="utf-8-sig", newline=""
        ) as stream:
            matches = [
                row for row in csv.DictReader(stream, delimiter="\t")
                if parse_hash(row["hash"], 0) == 0x9E7D3959
            ]
        self.assertEqual(len(matches), 1)
        self.assertTrue(matches[0]["translation"].startswith("\n Новая игра\n"))
        self.assertEqual(source_hash(matches[0]["source"]), 0x9E7D3959)


if __name__ == "__main__":
    unittest.main()
