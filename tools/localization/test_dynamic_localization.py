#!/usr/bin/env python3
"""Regression tests for Russian dynamic-string templates after UTF-8 migration."""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[2]
CATALOGUE = ROOT / "localization" / "ru" / "strings-dynamic.tsv"
PLACEHOLDER_RE = re.compile(r"@[A-Z_][A-Z0-9_]*\\d*", re.IGNORECASE)

# Runtime values are deliberately Cyrillic so a broken code-page conversion or
# an untranslated template fragment is visible in the rendered result.
VALUES = {
    "@CITYNAME": "Санто-Доминго",
    "@CITYNAME__MALE": "Санто-Доминго",
    "@CITYNAME__FEMALE": "Санто-Доминго",
    "@SHIPNAME": "Морская звезда",
    "@SHIPNAME__MALE": "Морская звезда",
    "@SHIPNAME__FEMALE": "Морская звезда",
    "@NPCNAME__MALE": "Иван",
    "@PCNAME__MALE": "Алексей",
    "@TOP10__MALE": "Чёрная Борода",
    "@__CHAR": "Алексей",
    "@__NUM": "42",
    "@NUM": "42",
    "@SHIPTYPE": "Фрегат",
    "@UPGRADE": "медная обшивка",
    "@UPGRADED": "медную обшивку",
    "@NATION": "Испания",
}

# These are complete English fragments that should never survive in the
# Russian translation once runtime placeholders have been expanded.
ENGLISH_RESIDUE_RE = re.compile(
    r"\\b(?:the|is a|headed for|which|I trust|Unfortunately|shipwright|"
    r"Sail Damage|Hull Damage|weeks out of|Home port of|Press|attack|"
    r"tons|guns|men|Mr\\.)\\b",
    re.IGNORECASE,
)


def load_rows() -> list[dict[str, str]]:
    with CATALOGUE.open("r", encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\\t")
        expected = ["hash", "source", "translation", "hash_offset"]
        if reader.fieldnames != expected:
            raise AssertionError(
                f"unexpected dynamic catalogue columns: {reader.fieldnames!r}"
            )
        return list(reader)


def render(template: str) -> str:
    def replace(match: re.Match[str]) -> str:
        token = match.group(0).upper()
        base = re.sub(r"\\d+$", "", token)
        if base not in VALUES:
            raise AssertionError(f"no runtime fixture value for {token}")
        return VALUES[base]

    return PLACEHOLDER_RE.sub(replace, template)


class DynamicLocalizationRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.rows = load_rows()

    def test_dynamic_catalogue_covers_all_runtime_placeholder_families(self) -> None:
        families = {
            re.sub(r"\\d+$", "", token.upper())
            for row in self.rows
            for token in PLACEHOLDER_RE.findall(row["translation"])
        }
        required = {
            "@CITYNAME",
            "@CITYNAME__MALE",
            "@CITYNAME__FEMALE",
            "@SHIPNAME",
            "@SHIPNAME__MALE",
            "@SHIPNAME__FEMALE",
            "@NPCNAME__MALE",
            "@PCNAME__MALE",
            "@TOP10__MALE",
            "@__CHAR",
            "@__NUM",
            "@SHIPTYPE",
            "@NUM",
            "@UPGRADE",
            "@UPGRADED",
            "@NATION",
        }
        self.assertTrue(required.issubset(families), sorted(required - families))

    def test_all_dynamic_templates_preserve_the_exact_placeholder_multiset(self) -> None:
        for row in self.rows:
            with self.subTest(hash=row["hash"]):
                source_tokens = Counter(
                    token.upper() for token in PLACEHOLDER_RE.findall(row["source"])
                )
                translated_tokens = Counter(
                    token.upper()
                    for token in PLACEHOLDER_RE.findall(row["translation"])
                )
                self.assertEqual(translated_tokens, source_tokens)

    def test_all_dynamic_templates_render_without_unresolved_tokens(self) -> None:
        for row in self.rows:
            if not PLACEHOLDER_RE.search(row["translation"]):
                continue
            with self.subTest(hash=row["hash"]):
                rendered = render(row["translation"])
                self.assertIsNone(PLACEHOLDER_RE.search(rendered))
                self.assertIn("42", rendered) if "@__NUM" in row["translation"].upper() or "@NUM" in row["translation"].upper() else None
                self.assertTrue(
                    any("А" <= character <= "я" or character in "Ёё" for character in rendered),
                    f"rendered string is not Russian: {rendered!r}",
                )
                self.assertNotIn("\\ufffd", rendered)
                self.assertEqual(rendered.encode("utf-8").decode("utf-8"), rendered)

    def test_rendered_dynamic_templates_contain_no_known_english_fragments(self) -> None:
        for row in self.rows:
            rendered = render(row["translation"])
            with self.subTest(hash=row["hash"], rendered=rendered):
                match = ENGLISH_RESIDUE_RE.search(rendered)
                self.assertIsNone(
                    match,
                    f"untranslated English fragment {match.group(0)!r}: {rendered!r}"
                    if match
                    else "",
                )

    def test_dynamic_name_and_nation_templates_substitute_cyrillic_values(self) -> None:
        examples = {
            "@CITYNAME": "Санто-Доминго",
            "@SHIPNAME": "Морская звезда",
            "@NPCNAME__MALE": "Иван",
            "@PCNAME__MALE": "Алексей",
            "@NATION": "Испания",
        }
        for family, value in examples.items():
            matching = [
                row for row in self.rows
                if any(
                    re.sub(r"\\d+$", "", token.upper()) == family
                    for token in PLACEHOLDER_RE.findall(row["translation"])
                )
            ]
            self.assertTrue(matching, f"no dynamic entries use {family}")
            rendered = render(matching[0]["translation"])
            self.assertIn(value, rendered)


if __name__ == "__main__":
    unittest.main()
