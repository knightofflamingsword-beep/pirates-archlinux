import csv
import tempfile
import unittest
from pathlib import Path

from validate_string_catalog import (\n    parse_hash,\n    read_bitmap_font_glyphs,\n    source_hash,\n    validate_catalogue,\n    validate_font_coverage,\n    validate_runtime_text_ini,\n)


ROOT = Path(__file__).resolve().parents[2]
CATALOGUE_HEADER = ("hash", "source", "translation", "source_encoding")
MAIN_MENU_SOURCE = (
    "\n Play Sid Meier's Pirates!\n"
    " Load A Game\n"
    " Change Your System Options\n"
    " Visit The Firaxis Website\n"
    " Visit The Hall Of Champions\n"
    " View Credits\n"
    " Quit\n"
)
MAIN_MENU_TRANSLATION = (
    "\n Новая игра\n"
    " Загрузить игру\n"
    " Настройки\n"
    " Сайт Firaxis\n"
    " Зал славы\n"
    " Авторы игры\n"
    " Выход\n"
)


def write_catalogue(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=CATALOGUE_HEADER,
            delimiter="\t",
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)


def make_row(
    source: str = "",
    translation: str = "Перевод",
    encoding: str = "cp1252",
) -> dict[str, str]:
    return {
        "hash": f"{source_hash(source, encoding):08X}" if source else "00000001",
        "source": source,
        "translation": translation,
        "source_encoding": encoding if source else "",
    }


class StringCatalogueValidatorTests(unittest.TestCase):
    def test_hash_matches_runtime_signed_byte_algorithm_for_cp1252_and_cp1251(self):
        self.assertEqual(source_hash("Café", "cp1252"), 0x00266713)
        self.assertEqual(source_hash("Привет", "cp1251"), 0x8C8404E0)

    def test_parse_hash_accepts_plain_and_prefixed_hex_values(self):
        self.assertEqual(parse_hash("9E7D3959", 1), 0x9E7D3959)
        self.assertEqual(parse_hash("0x9e7d3959", 1), 0x9E7D3959)

    def test_rejects_missing_or_malformed_hash(self):
        for value in ("", "123456789", "not-hex", "1_0", "+1", "-1"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "invalid hash"):
                parse_hash(value, 7)

    def test_runtime_text_ini_must_match_catalogue_translation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            catalogue = root / "catalogue.tsv"
            runtime = root / "text.ini"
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
            runtime.write_bytes("[SHIPTYPE]\nType = __VAR\nValue = Боевое каноэ\n".encode("cp1251"))
            self.assertEqual(validate_runtime_text_ini(catalogue, runtime), 1)
            runtime.write_bytes("[SHIPTYPE]\nType = __VAR\nValue = Боевая каноэ\n".encode("cp1251"))
            with self.assertRaisesRegex(ValueError, "differs from catalogue"):
                validate_runtime_text_ini(catalogue, runtime)

    def test_accepts_matching_placeholders_and_repetitions(self):
        source = (
            "@SHIPNAME__FEMALE0 follows @CITYNAME__MALE1: "
            "@__NUM0 and @__NUM0"
        )
        translation = (
            "@SHIPNAME__FEMALE0 идет за @CITYNAME__MALE1: "
            "@__NUM0 и @__NUM0"
        )
        with tempfile.TemporaryDirectory() as temporary:
            catalogue = Path(temporary) / "strings.tsv"
            write_catalogue(catalogue, [make_row(source, translation)])
            self.assertEqual(validate_catalogue(catalogue), 1)

    def test_rejects_missing_extra_changed_or_repeated_placeholders(self):
        cases = (
            ("@SHIPNAME__FEMALE0 @__NUM0", "@SHIPNAME__FEMALE0"),
            ("@SHIPNAME__FEMALE0", "@SHIPNAME__MALE0"),
            ("@CITYNAME__MALE0", "@CITYNAME__MALE0 @__NUM1"),
            ("@__NUM0 @__NUM0", "@__NUM0"),
        )
        for source, translation in cases:
            with self.subTest(source=source, translation=translation), tempfile.TemporaryDirectory() as temporary:
                catalogue = Path(temporary) / "strings.tsv"
                write_catalogue(catalogue, [make_row(source, translation)])
                with self.assertRaisesRegex(ValueError, "placeholder mismatch"):
                    validate_catalogue(catalogue)

    def test_allows_imported_rows_without_source_text(self):
        with tempfile.TemporaryDirectory() as temporary:
            catalogue = Path(temporary) / "strings.tsv"
            write_catalogue(
                catalogue,
                [make_row(translation="@SHIPNAME__FEMALE0 прибыл")],
            )
            self.assertEqual(validate_catalogue(catalogue), 1)

    def test_rejects_duplicate_hashes_across_static_and_dynamic_catalogues(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            static = root / "strings.tsv"
            dynamic = root / "strings-dynamic.tsv"
            write_catalogue(static, [make_row(translation="Статика")])
            write_catalogue(dynamic, [make_row(translation="Динамика")])
            with self.assertRaisesRegex(ValueError, "duplicate hash"):
                validate_catalogue(static)

    def test_handles_quoted_multiline_source_and_translation(self):
        source = "First line\nSecond line"
        translation = "Первая строка\nВторая строка"
        with tempfile.TemporaryDirectory() as temporary:
            catalogue = Path(temporary) / "strings.tsv"
            write_catalogue(catalogue, [make_row(source, translation, "ascii")])
            self.assertEqual(validate_catalogue(catalogue), 1)

    def test_current_main_menu_block_has_a_real_russian_translation(self):
        catalogue = ROOT / "localization" / "ru" / "strings.tsv"
        with catalogue.open("r", encoding="utf-8-sig", newline="") as stream:
            matches = [
                entry
                for entry in csv.DictReader(stream, delimiter="\t")
                if parse_hash(entry["hash"], 0) == 0x9E7D3959
            ]

        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["source"], MAIN_MENU_SOURCE)
        self.assertEqual(matches[0]["translation"], MAIN_MENU_TRANSLATION)
        self.assertEqual(
            source_hash(matches[0]["source"], matches[0]["source_encoding"]),
            0x9E7D3959,
        )


if __name__ == "__main__":
    unittest.main()
