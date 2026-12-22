import tempfile
import unittest
from pathlib import Path

from build_overlay import apply_text_ini, apply_timed_text, build_overlay, decode_source, encode_runtime_text


class OverlayBuilderTests(unittest.TestCase):
    def test_text_ini_replaces_only_the_requested_group_value(self):
        source = "; keep comment\n[GROUP]\nType = __VAR\nValue = Hello\nValue = Keep me\n"
        result, used = apply_text_ini(source, {"GROUP:0": ("Hello", "Привет")})
        self.assertIn("Value = Привет\n", result)
        self.assertIn("Value = Keep me\n", result)
        self.assertEqual(used, {"GROUP:0"})

    def test_yo_letters_fall_back_to_available_font_glyphs(self):
        self.assertEqual(encode_runtime_text("Ёжик и ёлка", "test"), "Ежик и елка".encode("utf-8"))

    def test_text_ini_rejects_source_mismatch(self):
        with self.assertRaisesRegex(ValueError, "source mismatch"):
            apply_text_ini("[GROUP]\nValue = Changed\n", {"GROUP:0": ("Hello", "Привет")})

    def test_timed_text_preserves_timing_and_translates_text_field(self):
        source = "\ufeff; intro\n;start,end,fadein,fadeout,text\n1, 2,3,4,Old subtitle\n"
        result, used = apply_timed_text(
            source, {"3": ("Old subtitle", "Новая надпись")}, "lang0/intro.txt"
        )
        self.assertTrue(result.startswith("\ufeff; intro\n"))
        self.assertIn("1, 2,3,4,Новая надпись\n", result)
        self.assertEqual(used, {"3"})


    def test_decode_source_rejects_legacy_single_byte_text(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "legacy.txt"
            source.write_bytes(b"\x80")
            with self.assertRaises(UnicodeDecodeError):
                decode_source(source)

    def test_build_overlay_writes_utf8_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            unpacked = root / "unpacked"
            output = root / "overlay"
            (unpacked / "Pak1").mkdir(parents=True)
            (unpacked / "lang0").mkdir(parents=True)
            (unpacked / "Pak1" / "text.ini").write_text(
                "[GROUP]\nValue = Hello\n", encoding="utf-8"
            )
            (unpacked / "lang0" / "intro.txt").write_text(
                "; header\n1,2,3,4,Hello\n", encoding="utf-8"
            )
            catalogue = root / "catalogue.tsv"
            catalogue.write_text(
                "resource\tkey\tsource\ttranslation\n"
                "text.ini\tGROUP:0\tHello\tПривет\n"
                "lang0/intro.txt\t2\tHello\tЗдравствуйте\n",
                encoding="utf-8",
            )
            written = build_overlay(unpacked, catalogue, output)
            self.assertEqual(len(written), 2)
            self.assertIn("Привет".encode("utf-8"), (output / "text.ini").read_bytes())
            self.assertEqual(
                (output / "lang0" / "intro.txt").read_bytes().splitlines()[-1],
                b"1,2,3,4," + "Здравствуйте".encode("utf-8"),
            )


if __name__ == "__main__":
    unittest.main()
