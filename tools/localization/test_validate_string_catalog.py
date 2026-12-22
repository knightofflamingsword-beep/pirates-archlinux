"""Focused edge-case tests for the Russian string catalogue validator."""

from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from validate_string_catalog import source_hash, validate_catalogue


HEADER = ("hash", "source", "translation", "source_encoding")


def write_catalogue(path: Path, rows: list[dict[str, str]], *, bom: bool = False) -> None:
    with path.open("w", encoding="utf-8-sig" if bom else "utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=HEADER, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def row(source: str = "", translation: str = "Перевод", encoding: str = "") -> dict[str, str]:
    return {
        "hash": f"{source_hash(source, encoding or 'cp1252'):08X}" if source else "00000001",
        "source": source,
        "translation": translation,
        "source_encoding": encoding,
    }


class StringCatalogueValidatorTests(unittest.TestCase):
    def test_accepts_utf8_bom_and_cp1252_source_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            catalogue = Path(temporary) / "strings.tsv"
            write_catalogue(catalogue, [row("Café", "Кафе", "cp1252")], bom=True)

            self.assertEqual(validate_catalogue(catalogue), 1)

    def test_rejects_malformed_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            catalogue = Path(temporary) / "strings.tsv"
            entry = row()
            entry["hash"] = "not-a-hash"
            write_catalogue(catalogue, [entry])

            with self.assertRaisesRegex(ValueError, "invalid hash"):
                validate_catalogue(catalogue)

    def test_rejects_duplicate_hash_between_static_and_dynamic_catalogues(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            static = root / "strings.tsv"
            dynamic = root / "strings-dynamic.tsv"
            write_catalogue(static, [row()])
            write_catalogue(dynamic, [row(translation="Динамический перевод")])

            with self.assertRaisesRegex(ValueError, "duplicate hash"):
                validate_catalogue(static)

    def test_rejects_translation_that_cannot_be_encoded_as_cp1251(self):
        with tempfile.TemporaryDirectory() as temporary:
            catalogue = Path(temporary) / "strings.tsv"
            write_catalogue(catalogue, [row(translation="Текст 🧭")])

            with self.assertRaisesRegex(ValueError, "not supported by CP1251"):
                validate_catalogue(catalogue)

    def test_requires_hash_source_and_translation_columns(self):
        with tempfile.TemporaryDirectory() as temporary:
            catalogue = Path(temporary) / "strings.tsv"
            catalogue.write_text("hash\tsource\n00000001\tHello\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "must contain hash, source and translation"):
                validate_catalogue(catalogue)

    def test_ignores_fully_empty_rows(self):
        with tempfile.TemporaryDirectory() as temporary:
            catalogue = Path(temporary) / "strings.tsv"
            write_catalogue(catalogue, [row()])
            with catalogue.open("a", encoding="utf-8") as stream:
                stream.write("\t\t\t\n")

            self.assertEqual(validate_catalogue(catalogue), 1)


if __name__ == "__main__":
    unittest.main()
