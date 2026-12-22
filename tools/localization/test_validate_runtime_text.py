import tempfile
import unittest
from pathlib import Path

from validate_runtime_text import RUNTIME_TEXT_MARKERS, validate_runtime_texts


class RuntimeTextValidationTests(unittest.TestCase):
    def write_resources(self, root: Path) -> None:
        for relative, marker in RUNTIME_TEXT_MARKERS.items():
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(marker.encode("cp1251"))

    def test_accepts_cp1251_runtime_resources(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.write_resources(root)
            self.assertEqual(validate_runtime_texts(root), len(RUNTIME_TEXT_MARKERS))

    def test_rejects_utf8_resource_even_when_it_is_valid_text(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.write_resources(root)
            path = root / "opedia_ENU.txt"
            path.write_bytes(RUNTIME_TEXT_MARKERS["opedia_ENU.txt"].encode("utf-8"))
            with self.assertRaisesRegex(ValueError, "saved as UTF-8"):
                validate_runtime_texts(root)

    def test_rejects_utf8_bom(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.write_resources(root)
            path = root / "lang0" / "piratesopening1_enu.txt"
            path.write_bytes(b"\xef\xbb\xbf" + RUNTIME_TEXT_MARKERS["lang0/piratesopening1_enu.txt"].encode("cp1251"))
            with self.assertRaisesRegex(ValueError, "UTF-8 BOM"):
                validate_runtime_texts(root)

    def test_rejects_missing_runtime_asset(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.write_resources(root)
            (root / "Credits_ENU.txt").unlink()
            with self.assertRaisesRegex(ValueError, "is missing"):
                validate_runtime_texts(root)


if __name__ == "__main__":
    unittest.main()
