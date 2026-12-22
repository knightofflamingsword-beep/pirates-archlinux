"""Repository-wide regression checks for the Russian localization assets."""

from __future__ import annotations

import csv
import re
import unittest
from collections import Counter, defaultdict
from pathlib import Path

from build_long_text import validate_credits, validate_pedia
from validate_string_catalog import utf8_hash_bytes, validate_catalogue

ROOT = Path(__file__).resolve().parents[2]
RU = ROOT / "localization" / "ru"
STRINGS = RU / "strings.tsv"
DYNAMIC = RU / "strings-dynamic.tsv"
CATALOGUE = RU / "catalogue.tsv"
TEXT_INI = RU / "text.ini"
PEDIA = RU / "opedia_ENU.txt"
CREDITS = RU / "Credits_ENU.txt"

EXPECTED_STRING_COLUMNS = ["hash", "hash_algorithm", "source", "translation", "hash_offset"]
EXPECTED_CATALOGUE_COLUMNS = ["resource", "key", "source", "translation"]
ALLOWED_TEXT_TYPES = {
    "__NUM", "__STR", "__CHAR", "__INITIAL", "__VAR", "__GEN", "__PER",
    "__MALE", "__FEMALE", "__NEUTER", "__MP", "__FP", "__NP", "__SING", "__PLUR",
}
KNOWN_CITY_DUPLICATES = {"Бильбао": 2}


def read_tsv(path: Path, expected_columns: list[str]) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if reader.fieldnames != expected_columns:
            raise AssertionError(
                f"{path.relative_to(ROOT)}: expected columns {expected_columns}, "
                f"found {reader.fieldnames}"
            )
        rows = list(reader)
    return rows


def read_text_resource(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def parse_text_ini(text: str) -> dict[str, dict[str, object]]:
    groups: dict[str, dict[str, object]] = {}
    current: dict[str, object] | None = None

    for line_number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith((";", "//")):
            continue
        if stripped.startswith("[") and stripped.endswith("]"):
            name = stripped[1:-1].strip()
            if not name or name in groups:
                raise AssertionError(f"text.ini:{line_number}: empty or duplicate group {name!r}")
            current = {"types": [], "values": []}
            groups[name] = current
            continue
        if current is None:
            continue

        key, separator, value = stripped.partition("=")
        if not separator:
            continue
        key = key.strip().casefold()
        value = value.strip()
        if key == "type":
            current["types"].append(value.upper())
        elif key == "value":
            current["values"].append(value)

    return groups


def parse_name_entries(path: Path) -> list[str]:
    text = read_text_resource(path)
    entries = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        value = line.strip()
        if not value or value.startswith(("#", ";")):
            continue
        name, separator, gender = value.rpartition(",")
        if not separator or gender.strip() not in {"M", "F", "N"}:
            raise AssertionError(
                f"{path.name}:{line_number}: expected a name followed by M/F/N, got {value!r}"
            )
        if not name.strip():
            raise AssertionError(f"{path.name}:{line_number}: empty name")
        entries.append(name.strip())
    return entries


class FullRussianLocalizationAuditTests(unittest.TestCase):
    def test_runtime_string_catalogues_pass_the_production_validator(self):
        count = validate_catalogue(STRINGS)
        self.assertGreater(count, 20_000)

    def test_both_string_catalogues_have_unique_hashes_and_translations(self):
        rows = read_tsv(STRINGS, EXPECTED_STRING_COLUMNS)
        dynamic = read_tsv(DYNAMIC, EXPECTED_STRING_COLUMNS)
        hashes = set()

        for path, catalogue in ((STRINGS, rows), (DYNAMIC, dynamic)):
            for row in catalogue:
                key_hash = row["hash"].strip().upper()
                self.assertRegex(
                    key_hash,
                    r"^(?:0X)?[0-9A-F]{1,8}$",
                    f"{path.name}: invalid hash {key_hash!r}",
                )
                identity = (row["hash_algorithm"], key_hash)
                self.assertNotIn(
                    identity,
                    hashes,
                    f"{path.name}: duplicate hash {key_hash} in {row['hash_algorithm']} namespace",
                )
                hashes.add(identity)
                if row["source"]:
                    self.assertEqual(row["hash_algorithm"], "utf8-unsigned")
                else:
                    self.assertEqual(row["hash_algorithm"], "legacy-signed")
                self.assertTrue(
                    row["translation"],
                    f"{path.name}: empty translation for {key_hash}",
                )

        self.assertTrue(
            all(row["source"] for row in dynamic),
            "Every expanded dynamic entry must retain its source phrase",
        )

    def test_catalogue_hash_bytes_are_explicit_and_encoding_independent(self):
        for path in (STRINGS, DYNAMIC):
            data = path.with_name(f"{path.stem}.hashes.bin").read_bytes()
            expected_offset = 0
            for row in read_tsv(path, EXPECTED_STRING_COLUMNS):
                if row["source"]:
                    self.assertEqual(int(row["hash_offset"]), expected_offset)
                    source_bytes = row["source"].encode("utf-8")
                    length = len(source_bytes)
                    self.assertEqual(data[expected_offset:expected_offset + length], source_bytes)
                    self.assertEqual(utf8_hash_bytes(source_bytes), int(row["hash"], 16))
                    expected_offset += length
                else:
                    self.assertEqual(row["hash_offset"], "")
            self.assertEqual(expected_offset, len(data))

    def test_text_ini_groups_have_one_valid_type_and_required_values(self):
        groups = parse_text_ini(read_text_resource(TEXT_INI))
        self.assertGreater(len(groups), 0)

        for name, group in groups.items():
            types = group["types"]
            values = group["values"]
            self.assertEqual(len(types), 1, f"[{name}] must have exactly one Type")
            self.assertIn(types[0], ALLOWED_TEXT_TYPES, f"[{name}] has unknown Type")
            if types[0] == "__VAR":
                self.assertGreater(len(values), 0, f"[{name}] __VAR has no values")

    def test_text_ini_catalogue_keys_point_to_existing_values(self):
        groups = parse_text_ini(read_text_resource(TEXT_INI))
        rows = read_tsv(CATALOGUE, EXPECTED_CATALOGUE_COLUMNS)
        available = {
            f"{group}:{index}"
            for group, data in groups.items()
            for index, _ in enumerate(data["values"])
        }

        for row in rows:
            if row["resource"] != "text.ini":
                continue
            self.assertIn(
                row["key"],
                available,
                f"catalogue key {row['key']} does not exist in localized text.ini",
            )

    def test_translation_catalogue_has_unique_complete_resource_keys(self):
        rows = read_tsv(CATALOGUE, EXPECTED_CATALOGUE_COLUMNS)
        keys = set()
        self.assertGreater(len(rows), 0)

        for row in rows:
            key = (row["resource"], row["key"])
            self.assertNotIn(key, keys, f"duplicate catalogue key {key}")
            keys.add(key)
            self.assertTrue(row["source"], f"missing source for {key}")
            self.assertTrue(row["translation"], f"missing translation for {key}")
            self.assertIn(
                row["resource"],
                {"text.ini", "lang0/piratesopening1_enu.txt", "lang0/piratesopening2_enu.txt"},
                f"unexpected localized resource {row['resource']}",
            )

    def test_nationality_and_anationality_values_are_consistent(self):
        rows = read_tsv(CATALOGUE, EXPECTED_CATALOGUE_COLUMNS)
        values: dict[str, dict[int, str]] = defaultdict(dict)
        for row in rows:
            match = re.fullmatch(r"(A?NATIONALITY):(\d+)", row["key"])
            if match:
                values[match.group(1)][int(match.group(2))] = row["translation"]

        self.assertEqual(values["NATIONALITY"], values["ANATIONALITY"])
        self.assertEqual(len(values["NATIONALITY"]), 8)

    def test_ship_type_catalogue_has_all_expected_ordered_entries(self):
        rows = read_tsv(CATALOGUE, EXPECTED_CATALOGUE_COLUMNS)
        ship_types = {}
        for row in rows:
            match = re.fullmatch(r"SHIPTYPE:(\d+)", row["key"])
            if match:
                ship_types[int(match.group(1))] = row["translation"]

        self.assertEqual(sorted(ship_types), list(range(27)))
        self.assertTrue(all(value.strip() for value in ship_types.values()))

    def test_dynamic_ship_phrases_do_not_contain_known_gender_errors(self):
        masculine_nationalities = (
            "английский", "испанский", "французский", "голландский",
            "индейский", "пиратский", "поселенческий", "иезуитский",
        )
        feminine_and_neuter_ships = (
            "бригантина", "прибрежная барка", "океанская барка",
            "боевое каноэ", "торговое судно", "большое торговое судно",
        )
        bad_patterns = [
            re.compile(
                rf"\b{re.escape(adjective)}\s+{re.escape(ship)}\b",
                re.IGNORECASE,
            )
            for adjective in masculine_nationalities
            for ship in feminine_and_neuter_ships
        ]
        rows = read_tsv(DYNAMIC, EXPECTED_STRING_COLUMNS)

        for row in rows:
            translation = row["translation"]
            for pattern in bad_patterns:
                self.assertIsNone(
                    pattern.search(translation),
                    f"dynamic hash {row['hash']}: possible gender mismatch: {translation!r}",
                )

    def test_interface_catalogues_do_not_contain_known_untranslated_phrases(self):
        untranslated = re.compile(r"\b(?:Good day|tons)\b", re.IGNORECASE)
        for path in (STRINGS, DYNAMIC):
            for row in read_tsv(path, EXPECTED_STRING_COLUMNS):
                self.assertIsNone(
                    untranslated.search(row["translation"]),
                    f"{path.name}: known untranslated phrase in {row['hash']}: "
                    f"{row['translation']!r}",
                )

    def test_pirateopedia_structure_and_links_are_balanced(self):
        text = read_text_resource(PEDIA)
        validate_pedia(text)
        for line_number, line in enumerate(text.splitlines(), start=1):
            if "<L:" not in line and "</L>" not in line:
                continue
            for match in re.finditer(r"<L:([^>]+)>(.*?)</L>", line):
                self.assertTrue(
                    match.group(1).strip(),
                    f"opedia_ENU.txt:{line_number}: empty link target",
                )
                self.assertTrue(
                    match.group(2).strip(),
                    f"opedia_ENU.txt:{line_number}: empty link label",
                )
            self.assertEqual(
                line.count("<L:"),
                line.count("</L>"),
                f"opedia_ENU.txt:{line_number}: link crosses a line or is malformed",
            )

    def test_pirateopedia_has_article_titles_and_image_resources(self):
        text = read_text_resource(PEDIA)
        titles = [
            line for line in text.splitlines()
            if line.startswith("%") and not line.startswith("%%")
        ]
        images = [line for line in text.splitlines() if line.startswith("#")]
        self.assertGreater(len(titles), 40)
        self.assertGreater(len(images), 40)

    def test_credits_formatting_is_valid(self):
        validate_credits(read_text_resource(CREDITS))

    def test_city_names_have_valid_gender_markers_and_known_duplicate_inventory(self):
        entries = parse_name_entries(RU / "CityNames_ENU.txt")
        duplicates = {
            name: count
            for name, count in Counter(entries).items()
            if count > 1
        }
        self.assertEqual(
            duplicates,
            KNOWN_CITY_DUPLICATES,
            "City-name duplicate inventory changed; inspect the original GOG list "
            "before updating the allowlist",
        )

    def test_ship_and_location_name_lists_have_valid_gender_markers(self):
        for filename in ("ShipNames_ENU.txt", "Location_Names_ENU.txt"):
            with self.subTest(filename=filename):
                entries = parse_name_entries(RU / filename)
                self.assertGreater(len(entries), 0)

    def test_repository_has_no_legacy_code_page_dependencies(self):
        forbidden = re.compile(
            r"\bcp[0-9]{3,5}\b|\bwindows[-_]?[0-9]{3,5}\b|"
            r"\biso[-_]8859[-_][0-9]+\b|\blatin[-_]?1\b|"
            + re.escape("source" + "_" + "encoding")
            + "|"
            + re.escape("iconv" + "_" + "open"),
            re.IGNORECASE,
        )
        text_suffixes = {".c", ".cc", ".cpp", ".h", ".hpp", ".py", ".md", ".txt", ".ini", ".yml", ".yaml", ".sh", ".cmake", ".tsv", ".json", ".toml", ".xml", ".props", ".targets", ".sln", ".vcxproj"}
        roots = (ROOT / "src", ROOT / "linux", ROOT / "milessrc", ROOT / "tests", ROOT / "tools", ROOT / "docs", ROOT / "localization", ROOT / ".github")
        offenders = []
        candidates = [path for path in ROOT.iterdir() if path.is_file()]
        for root in roots:
            if root.exists():
                candidates.extend(root.rglob("*"))
        for path in candidates:
            if not path.is_file() or path.suffix.lower() not in text_suffixes:
                continue
            try:
                text = path.read_text(encoding="utf-8-sig")
            except UnicodeDecodeError:
                continue
            for line_number, line in enumerate(text.splitlines(), start=1):
                if forbidden.search(line):
                    offenders.append(f"{path.relative_to(ROOT)}:{line_number}: {line.strip()}")
        self.assertEqual(offenders, [], "legacy code-page dependency found:\\n" + "\\n".join(offenders))

    def test_all_required_localization_resources_exist_and_are_nonempty(self):
        required = (
            STRINGS, DYNAMIC, CATALOGUE, TEXT_INI, PEDIA, CREDITS,
            RU / "CityNames_ENU.txt", RU / "Location_Names_ENU.txt",
            RU / "ShipNames_ENU.txt", RU / "PirateNames_ENU.txt",
        )
        for path in required:
            self.assertTrue(path.is_file(), f"missing localization resource: {path}")
            self.assertGreater(path.stat().st_size, 0, f"empty localization resource: {path}")


if __name__ == "__main__":
    unittest.main()
