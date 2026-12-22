import io
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "fpk"))
import unfpk


def make_archive(entries, version=2):
    directory = bytearray(struct.pack("<II", version, len(entries)))
    payload = bytearray()
    for name, body in entries:
        raw = name if isinstance(name, bytes) else name.encode("utf-8")
        directory.extend(struct.pack("<I", len(raw)))
        encrypted = bytes(1 if byte == 0xFF else byte + 1 for byte in raw)
        directory.extend(encrypted)
        directory.extend(b"\0" * ((-len(raw)) & 3))
        directory.extend(struct.pack("<QII", 123456789, len(body), 0))
    pos = len(directory)
    cursor = 8
    for name, body in entries:
        raw = name if isinstance(name, bytes) else name.encode("utf-8")
        metadata = cursor + 4 + ((len(raw) + 3) & ~3)
        struct.pack_into("<I", directory, metadata + 12, pos)
        pos += len(body)
        cursor = metadata + 16
        payload.extend(body)
    return bytes(directory + payload)


class UnfpkTests(unittest.TestCase):
    def test_extracts_files_and_nested_paths(self):
        archive_data = make_archive([
            ("UI\\menu.txt", b"hello"),
            ("Assets/ru.txt", "Привет".encode("utf-8")),
            ("Документы/я.txt", b"cyrillic-name"),
        ], version=1)
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / "Pak0.FPK"
            archive.write_bytes(archive_data)
            with archive.open("rb") as source:
                entries = unfpk.read_entries(source, len(archive_data))
            self.assertEqual([e.name for e in entries], [
                "UI\\menu.txt", "Assets/ru.txt", "Документы/я.txt"
            ])
            root = Path(temp) / "out"
            root.mkdir()
            destination = root / "Pak0"
            destination.mkdir()
            with archive.open("rb") as source:
                unfpk.extract(source, entries, root, destination, True)
            self.assertEqual((destination / "UI" / "menu.txt").read_bytes(), b"hello")
            self.assertEqual((destination / "Assets" / "ru.txt").read_bytes(), "Привет".encode("utf-8"))
            self.assertEqual((destination / "Документы" / "я.txt").read_bytes(), b"cyrillic-name")

    def test_rejects_non_utf8_archive_filename(self):
        data = make_archive([(b"\xff", b"x")])
        with self.assertRaisesRegex(ValueError, "filename is not valid UTF-8"):
            unfpk.read_entries(io.BytesIO(data), len(data))

    def test_accepts_game_supported_versions(self):
        for version in (0, 1, 2):
            data = make_archive([], version=version)
            self.assertEqual(unfpk.read_entries(io.BytesIO(data), len(data)), [])

    def test_rejects_version_above_game_limit(self):
        data = make_archive([], version=3)
        with self.assertRaisesRegex(ValueError, "unsupported FPK version"):
            unfpk.read_entries(io.BytesIO(data), len(data))

    def test_rejects_truncated_directory(self):
        data = struct.pack("<II", 2, 1) + struct.pack("<I", 1) + b"b" + b"\0" * 3 + b"\0" * 15
        with self.assertRaisesRegex(ValueError, "truncated FPK"):
            unfpk.read_entries(io.BytesIO(data), len(data))

    def test_rejects_path_traversal(self):
        with self.assertRaisesRegex(ValueError, "unsafe archive path"):
            unfpk.safe_name("../outside.txt")
        with self.assertRaisesRegex(ValueError, "absolute Windows path"):
            unfpk.safe_name("C:\\outside.txt")

    def test_rejects_payload_outside_archive(self):
        data = bytearray(make_archive([("file.bin", b"x")]))
        struct.pack_into("<I", data, 32, len(data) + 1)
        with self.assertRaisesRegex(ValueError, "outside archive"):
            unfpk.read_entries(io.BytesIO(data), len(data))


if __name__ == "__main__":
    unittest.main()
