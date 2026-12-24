import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from build_name_lists import build_name_lists, clean_runtime_text, encode_runtime_text, read_text


class NameListBuilderTests(unittest.TestCase):
    def write_sources(self, root: Path, translated: dict[str, str] | None = None) -> tuple[Path, Path]:
        gog = root / "gog"
        one_c = root / "one-c"
        (gog / "lang0").mkdir(parents=True)
        one_c.mkdir(parents=True)
        originals = {
            "citynames_enu.txt": "#CITY_NAMES\nAntigua, M\nBarbados, M\n",
            "location_names_enu.txt": "#SPANISH VILLAGE NAMES\nHavana, M\nAlbuquerque-Nuevo, M\n",
            "shipnames_enu.txt": (
                "#FRENCH MERCHANT SHIPS\nIntegrity, M\nOak Heart, M\n"
                "#DUTCH MERCHANT SHIPS\nSouth Sea, M\n"
                "#DUTCH WARSHIPS\nAlarm, M\n"
                "#FRENCH WARSHIPS\nVestal, M\n"
                "#DUTCH PIRATES\nViper, M\n"
                "#PIRATE MERCHANT SHIPS\nVictory, M\n"
            ),
            "piratenames_enu.txt": "; Names stay in this order\n#TOP10\nHenry Morgan\nCaptain Kidd\n",
        }
        for name, original in originals.items():
            (gog / "lang0" / name).write_text(original, encoding="utf-8-sig", newline="")
            value = (translated or {}).get(name)
            if value is None:
                if name == "shipnames_enu.txt":
                    value = (
                        "#FRENCH MERCHANT SHIPS\nПорядочность, M\nСердце дуба, M\n"
                        "#DUTCH MERCHANT SHIPS\nЮжное море, M\n"
                        "#DUTCH WARSHIPS\nТревога, M\n"
                        "#FRENCH WARSHIPS\nВесталка, M\n"
                        "#DUTCH PIRATES\nГадюка, M\n"
                        "#PIRATE MERCHANT SHIPS\nПобеда, M\n"
                    )
                else:
                    value = (
                        original.replace("Antigua", "Антигуа")
                        .replace("Barbados", "Барбадос")
                        .replace("Havana", "Гавана")
                        .replace("Albuquerque-Nuevo", "Альбукерке-Нуэво")
                        .replace("Henry Morgan", "Генри Морган")
                        .replace("Captain Kidd", "Кэп Инкогнито")
                    )
            (one_c / name).write_text(value, encoding="utf-8-sig", newline="")
        return gog, one_c

    def test_generates_four_explicit_utf8_files_and_preserves_cp1251_fallbacks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            gog, one_c = self.write_sources(root)
            output = root / "output"
            output.mkdir()
            old_cp1251 = {}
            for stem in ("CityNames", "Location_Names", "ShipNames", "PirateNames"):
                path = output / f"{stem}_ENU.txt"
                old_cp1251[path.name] = f"pinned-{stem}".encode("ascii")
                path.write_bytes(old_cp1251[path.name])
            written = build_name_lists(gog, one_c, output, 1251)
            self.assertEqual([p.name for p in written], [
                "CityNames_UTF8_ENU.txt", "Location_Names_UTF8_ENU.txt",
                "ShipNames_UTF8_ENU.txt", "PirateNames_UTF8_ENU.txt",
            ])
            for name, expected in old_cp1251.items():
                self.assertEqual((output / name).read_bytes(), expected)
            utf8 = (output / "CityNames_UTF8_ENU.txt").read_bytes()
            self.assertFalse(utf8.startswith(b"\xef\xbb\xbf"))
            self.assertIn("Антигуа".encode("utf-8"), utf8)
            self.assertEqual(utf8.decode("utf-8"), "#CITY_NAMES\nАнтигуа, M\nБарбадос, M\n")

    def test_reads_utf16le_source_and_writes_bomless_utf8_variant(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            gog, one_c = self.write_sources(root)
            source = one_c / "citynames_enu.txt"
            source.write_bytes("#CITY_NAMES\r\nЁж, M\r\nёлка, F\r\n".encode("utf-16"))
            (gog / "lang0" / "citynames_enu.txt").write_bytes(
                "#CITY_NAMES\r\nCity, M\r\nTree, F\r\n".encode("utf-16")
            )
            output = root / "output"
            build_name_lists(gog, one_c, output)
            utf8 = (output / "CityNames_UTF8_ENU.txt").read_bytes()
            self.assertFalse(utf8.startswith(b"\xef\xbb\xbf"))
            self.assertEqual(utf8.decode("utf-8"), "#CITY_NAMES\r\nЁж, M\r\nёлка, F\r\n")

    def test_generated_utf8_preserves_yo_letters(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            gog, one_c = self.write_sources(root, {"citynames_enu.txt": "#CITY_NAMES\nЁж, M\nёлка, F\n"})
            output = root / "output"
            build_name_lists(gog, one_c, output)
            self.assertIn("Ёж".encode("utf-8"), (output / "CityNames_UTF8_ENU.txt").read_bytes())

    def test_gender_metadata_overrides_are_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            gog, one_c = self.write_sources(root)
            output = root / "output"
            build_name_lists(gog, one_c, output)
            text = (output / "ShipNames_UTF8_ENU.txt").read_text(encoding="utf-8")
            for row in (
                "Порядочность, F", "Сердце дуба, N", "Весталка, F",
                "Южное море, N", "Тревога, F", "Гадюка, F", "Победа, F",
            ):
                with self.subTest(row=row):
                    self.assertEqual(text.count(row), 1)

    def test_rejects_a_different_section_layout_and_invalid_gender(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            gog, one_c = self.write_sources(root)
            (one_c / "shipnames_enu.txt").write_text("#OTHER\nНинья, F\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "structure"):
                build_name_lists(gog, one_c, root / "out")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            gog, one_c = self.write_sources(root)
            (one_c / "citynames_enu.txt").write_text(
                "#CITY_NAMES\nАнтигуа, X\nБарбадос, M\n", encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "M/F/N"):
                build_name_lists(gog, one_c, root / "out")

    def test_codepage_1252_is_strict_and_does_not_emit_cp1251_bytes(self):
        with self.assertRaisesRegex(ValueError, r"U\+0410.*CP1252"):
            encode_runtime_text("Антигуа", "citynames_enu.txt", 1252)

        # Both pages represent the em dash and euro sign, but the euro byte
        # differs (0x88 in CP1251, 0x80 in CP1252). Compare exact output bytes
        # so using the wrong configured page cannot pass by round-tripping.
        text = "Price € —"
        encoded_cp1251 = encode_runtime_text(text, "sample.txt", 1251)
        encoded_cp1252 = encode_runtime_text(text, "sample.txt", 1252)
        self.assertEqual(encoded_cp1251, text.encode("cp1251"))
        self.assertEqual(encoded_cp1252, text.encode("cp1252"))
        self.assertNotEqual(encoded_cp1251, encoded_cp1252)

        for codepage in (1251, 1252):
            with self.subTest(codepage=codepage):
                with self.assertRaisesRegex(ValueError, r"U\+03A9"):
                    encode_runtime_text("Pirate Ω", "sample.txt", codepage)

    def test_strips_1c_markup_and_rejects_control_characters(self):
        source = "^U[Сент]-Киттс, M; ^U[Пор]-^U[де]-Пэ, M\r\n"
        self.assertEqual(clean_runtime_text(source), "Сент-Киттс, M; Пор-де-Пэ, M\r\n")
        self.assertEqual(encode_runtime_text(source, "citynames_enu.txt").decode("cp1251"),
                         "Сент-Киттс, M; Пор-де-Пэ, M\r\n")
        for value in ("name\tmetadata", "name\x85text"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "control character"):
                    encode_runtime_text(value, "sample.txt")

    def test_conversion_error_does_not_publish_any_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            gog, one_c = self.write_sources(root)
            pirate_file = one_c / "piratenames_enu.txt"
            pirate_file.write_text(
                pirate_file.read_text(encoding="utf-8").replace("Кэп Инкогнито", "Кэп Инкогнито Ω"),
                encoding="utf-8", newline=""
            )
            output = root / "output"
            output.mkdir()
            with self.assertRaisesRegex(ValueError, r"U\+03A9"):
                build_name_lists(gog, one_c, output)
            self.assertEqual(list(output.iterdir()), [])

    def test_staging_write_error_keeps_previous_output_set_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            gog, one_c = self.write_sources(root)
            output = root / "output"
            output.mkdir()
            previous = {}
            for name in (
                "CityNames_UTF8_ENU.txt", "Location_Names_UTF8_ENU.txt",
                "ShipNames_UTF8_ENU.txt", "PirateNames_UTF8_ENU.txt",
            ):
                previous[name] = ("old:" + name).encode("utf-8")
                (output / name).write_bytes(previous[name])
            original = Path.write_bytes
            calls = {"count": 0}
            def fail_during_stage(path: Path, data: bytes) -> int:
                if path.parent.name.startswith(".name-tables-"):
                    calls["count"] += 1
                    if calls["count"] == 2:
                        raise OSError("injected staging failure")
                return original(path, data)
            with patch.object(Path, "write_bytes", fail_during_stage):
                with self.assertRaisesRegex(OSError, "injected staging failure"):
                    build_name_lists(gog, one_c, output)
            for name, data in previous.items():
                self.assertEqual((output / name).read_bytes(), data)
            self.assertEqual(sorted(p.name for p in output.iterdir()), sorted(previous))

    def test_mid_publication_failure_restores_the_previous_set(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            gog, one_c = self.write_sources(root)
            output = root / "output"
            output.mkdir()
            previous, fallback_previous = {}, {}
            for name in (
                "CityNames_UTF8_ENU.txt", "Location_Names_UTF8_ENU.txt",
                "ShipNames_UTF8_ENU.txt", "PirateNames_UTF8_ENU.txt",
            ):
                previous[name] = ("previous:" + name).encode("utf-8")
                (output / name).write_bytes(previous[name])
            for name in (
                "CityNames_ENU.txt", "Location_Names_ENU.txt",
                "ShipNames_ENU.txt", "PirateNames_ENU.txt",
            ):
                fallback_previous[name] = ("fallback:" + name).encode("ascii")
                (output / name).write_bytes(fallback_previous[name])

            original_replace = os.replace
            injected = {"published": 0, "failed": False}

            def fail_second_publish_once(source: Path, destination: Path) -> None:
                if source.parent.name.startswith(".name-tables-") and destination.parent == output:
                    injected["published"] += 1
                    if injected["published"] == 2 and not injected["failed"]:
                        injected["failed"] = True
                        raise OSError("injected publication failure")
                original_replace(source, destination)

            with patch.object(os, "replace", fail_second_publish_once):
                with self.assertRaisesRegex(OSError, "injected publication failure"):
                    build_name_lists(gog, one_c, output)
            for name, data in previous.items():
                self.assertEqual((output / name).read_bytes(), data)
            for name, data in fallback_previous.items():
                self.assertEqual((output / name).read_bytes(), data)

    def test_rejects_utf16be_and_embedded_nul(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.txt"
            path.write_bytes(b"\xfe\xff" + "text".encode("utf-16-be"))
            with self.assertRaisesRegex(ValueError, "UTF-16BE"):
                read_text(path)
            path.write_bytes(b"a\x00b")
            with self.assertRaisesRegex(ValueError, "embedded NUL"):
                read_text(path)


if __name__ == "__main__":
    unittest.main()
