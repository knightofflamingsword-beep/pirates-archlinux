#!/usr/bin/env python3
"""Regression tests for Russian dynamic-string templates after UTF-8 migration."""

from __future__ import annotations

import csv
from pathlib import Path
import re
import unittest

from validate_string_catalog import PLACEHOLDER_RE, placeholders, read_bitmap_font_glyphs


ROOT = Path(__file__).resolve().parents[2]
RU = ROOT / "localization" / "ru"
CATALOGUE = RU / "strings-dynamic.tsv"
TEXT_INI = RU / "text.ini"
RUSSIAN_FONTS = (
    "capt kidd 30pt.fnt",
    "capt kidd 48pt.fnt",
    "newfontwithbuttons_150.fnt",
    "pirateshand.fnt",
    "signupfont_48pt.fnt",
)
GENDER_SUFFIX = re.compile(r"__(?:MALE|FEMALE|NEUTER|MP|FP|NP)(?=\\d*$)")

# These groups are runtime-provided names rather than text.ini lookup tables.
# Keep the examples in the same alphabet and glyph repertoire as the game.
RUNTIME_NAME_VALUES = {
    "CITYNAME": "Санто-Доминго",
    "SHIPNAME": "Морская звезда",
    "PCNAME": "Алексей",
    "NPCNAME": "Иван",
    "TOP10": "Черная Борода",
    "EVILNAME": "Мендоса",
    "FAMTEXT": "Алексей",
    "CHAR": "А",
    "NUM": "42",
}


def read_text_ini_values() -> dict[str, list[str]]:
    """Read lookup values from the actual Russian runtime text.ini."""
    values: dict[str, list[str]] = {}
    current_group: str | None = None
    with TEXT_INI.open("r", encoding="utf-8-sig") as stream:
        for line in stream:
            section = re.fullmatch(r"\s*\[([A-Za-z0-9_]+)\]\s*", line)
            if section:
                current_group = section.group(1).upper()
                values.setdefault(current_group, [])
                continue
            value = re.match(r"\s*Value\s*=\s*(.*?)\s*$", line, re.IGNORECASE)
            if current_group and value:
                values[current_group].append(value.group(1))
    return values


def read_rows() -> list[dict[str, str]]:
    with CATALOGUE.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        expected = ["hash", "source", "translation", "hash_offset"]
        if reader.fieldnames != expected:
            raise AssertionError(
                f"unexpected dynamic catalogue columns: {reader.fieldnames!r}"
            )
        return list(reader)


def placeholder_group(token: str, known_groups: set[str]) -> str:
    """Resolve a token against declared group names without stripping group digits."""
    body = token[1:].upper()
    for group in sorted(known_groups, key=len, reverse=True):
        for prefix in (group, f"__{group}"):
            if not body.startswith(prefix):
                continue
            suffix = body[len(prefix):]
            if re.fullmatch(r"(?:(?:__(?:MALE|FEMALE|NEUTER|MP|FP|NP))?\d*)", suffix):
                return group
    raise AssertionError(f"placeholder has no text.ini group: {token}")


def build_runtime_values(groups: dict[str, list[str]], tokens: set[str]) -> dict[str, str]:
    known_groups = set(groups) | set(RUNTIME_NAME_VALUES)
    values: dict[str, str] = {}
    for token in tokens:
        group = placeholder_group(token, known_groups)
        candidates = groups.get(group, [])
        value = candidates[0] if candidates else RUNTIME_NAME_VALUES.get(group)
        if value is None:
            raise AssertionError(f"no runtime fixture value for {token} ({group})")
        values[token] = value
    return values


def normalized_token_sequence(value: str) -> list[str]:
    """Preserve token order and numeric indices while allowing gender variants."""
    result = []
    for token in PLACEHOLDER_RE.findall(value):
        token = token.upper()
        token = GENDER_SUFFIX.sub("__GENDER", token)
        result.append(token)
    return result


class DynamicLocalizationRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.rows = read_rows()
        cls.groups = read_text_ini_values()
        cls.tokens = {
            token.upper()
            for row in cls.rows
            for token in PLACEHOLDER_RE.findall(row["translation"])
        }
        cls.values = build_runtime_values(cls.groups, cls.tokens)
        glyph_tables = [
            read_bitmap_font_glyphs(RU / font_name)
            for font_name in RUSSIAN_FONTS
        ]
        cls.supported_glyphs = set.intersection(*glyph_tables)

    def render(self, template: str) -> str:
        return PLACEHOLDER_RE.sub(
            lambda match: self.values[match.group(0).upper()],
            template,
        )

    def test_dynamic_catalogue_covers_core_runtime_families(self) -> None:
        groups = {
            placeholder_group(token, set(self.groups) | set(RUNTIME_NAME_VALUES))
            for token in self.tokens
        }
        required = {"CITYNAME", "SHIPNAME", "NATION", "SHIPTYPE"}
        self.assertTrue(required.issubset(groups), sorted(required - groups))

    def test_all_dynamic_templates_preserve_placeholder_multisets(self) -> None:
        for row in self.rows:
            with self.subTest(hash=row["hash"]):
                self.assertEqual(
                    placeholders(row["source"]),
                    placeholders(row["translation"]),
                )

    def test_all_dynamic_templates_preserve_indexed_placeholder_order(self) -> None:
        for row in self.rows:
            with self.subTest(hash=row["hash"]):
                self.assertEqual(
                    normalized_token_sequence(row["source"]),
                    normalized_token_sequence(row["translation"]),
                )

    def test_static_template_skeletons_are_russian(self) -> None:
        for row in self.rows:
            skeleton = PLACEHOLDER_RE.sub(" ", row["translation"])
            with self.subTest(hash=row["hash"]):
                self.assertIsNone(
                    re.search(r"[A-Za-z]{3,}", skeleton),
                    f"Latin text remains in Russian template: {skeleton!r}",
                )
                letters = re.findall(r"[A-Za-zА-Яа-я]", skeleton)
                self.assertFalse(
                    letters and not any("А" <= char <= "я" for char in letters),
                    f"template has no Russian letters outside placeholders: {skeleton!r}",
                )

    def test_rendered_templates_use_only_supported_bitmap_font_glyphs(self) -> None:
        ignored = set(" \r\n\t")
        for row in self.rows:
            rendered = self.render(row["translation"])
            missing = sorted(
                {
                    ord(character)
                    for character in rendered
                    if character not in ignored and ord(character) not in self.supported_glyphs
                }
            )
            with self.subTest(hash=row["hash"]):
                self.assertFalse(
                    missing,
                    "rendered text contains unsupported bitmap-font glyphs: "
                    + ", ".join(f"U+{code:04X}" for code in missing),
                )

    def test_dynamic_values_come_from_runtime_localization_data(self) -> None:
        examples = {
            "CITYNAME": "Санто-Доминго",
            "SHIPNAME": "Морская звезда",
            "NATION": self.groups["NATION"][0],
            "SHIPTYPE": self.groups["SHIPTYPE"][0],
        }
        for group, expected in examples.items():
            tokens = [
                token for token in self.tokens
                if placeholder_group(token, set(self.groups) | set(RUNTIME_NAME_VALUES)) == group
            ]
            self.assertTrue(tokens, f"no dynamic entries use {group}")
            token = tokens[0]
            self.assertEqual(self.values[token], expected)


if __name__ == "__main__":
    unittest.main()
