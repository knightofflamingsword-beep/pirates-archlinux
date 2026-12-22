"""Focused edge-case tests for the Russian string catalogue validator."""

from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from validate_string_catalog import utf8_hash_bytes, validate_catalogue


HEADER = ("hash", "hash_algorithm", "source", "translation", "hash_offset")


def write_catalogue(path: Path, rows: list[dict[str, str]], *, bom: bool = False) -> None:
    byte_data = bytearray()
    stored_rows = []
    for original in rows:
        entry = dict(original)
        encoded = bytes.fromhex(entry.pop("_hash_bytes", ""))
        entry["hash_algorithm"] = "utf8-unsigned" if entry["source"] else "legacy-signed"
        entry["hash_offset"] = str(len(byte_data)) if entry["source"] else ""
        byte_data.extend(encoded)
        stored_rows.append(entry)
    with path.open("w", encoding="utf-8-sig" if bom else "utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=HEADER, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(stored_rows)
    path.with_name(f"{path.stem}.hashes.bin").write_bytes(byte_data)


def row(source: str = "", translation: str = "Перевод", hash_bytes: str = "") -> dict[str, str]:
    if source and not hash_bytes:
        hash_bytes = source.encode("utf-8").hex().upper()
    return {
        "hash": f"{utf8_hash_bytes(bytes.fromhex(hash_bytes)):08X}" if source else "00000001",
        "hash_algorithm": "utf8-unsigned" if source else "legacy-signed",
        "source": source,
        "translation": translation,
        "hash_offset": "",
        "_hash_bytes": hash_bytes,
    }


class StringCatalogueValidatorTests(unittest.TestCase):
    def test_accepts_utf8_bom_and_stored_source_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            catalogue = Path(temporary) / "strings.tsv"
            write_catalogue(catalogue, [row("Café", "Кафе", "436166C3A9")], bom=True)

            self.assertEqual(validate_catalogue(catalogue), 1)

    def test_rejects_noncontiguous_source_hash_offsets(self):
        with tempfile.TemporaryDirectory() as temporary:
            catalogue = Path(temporary) / "strings.tsv"
            entry = row("Hello", "Привет")
            write_catalogue(catalogue, [entry])
            content = catalogue.read_text(encoding="utf-8").replace("\t0\n", "\t1\n")
            catalogue.write_text(content, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash_offset is not contiguous"):
                validate_catalogue(catalogue)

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

    def test_accepts_unicode_translation_beyond_legacy_single_byte_code_pages(self):
        with tempfile.TemporaryDirectory() as temporary:
            catalogue = Path(temporary) / "strings.tsv"
            write_catalogue(catalogue, [row(translation="Текст 🧭")])

            self.assertEqual(validate_catalogue(catalogue), 1)

    def test_requires_hash_source_and_translation_columns(self):
        with tempfile.TemporaryDirectory() as temporary:
            catalogue = Path(temporary) / "strings.tsv"
            catalogue.write_text("hash\tsource\n00000001\tHello\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "must contain hash, hash_algorithm, source, translation and hash_offset"):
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
