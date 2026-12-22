"""Guard the reduced Gamebryo source tree against missing or unnecessary build inputs."""

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "third_party/gamebryo-1.2.2/source"
PORT = ROOT / "tools/gamebryo/port.py"

EXPECTED_LIBRARIES = [
    ("NiSystem", "CoreLibs/NiSystem", "Release|Win32"),
    ("NiMain", "CoreLibs/NiMain", "Release|Win32"),
    ("NiAnimation", "CoreLibs/NiAnimation", "Release|Win32"),
    ("NiCollision", "CoreLibs/NiCollision", "Release|Win32"),
    ("NiParticle", "CoreLibs/NiParticle", "Release|Win32"),
    ("NiOldParticle", "CoreLibs/NiOldParticle", "Release|Win32"),
    ("NiDX9Renderer", "CoreLibs/NiDX9Renderer", "Release|Win32"),
    ("NSBShaderLib", "ToolLibs/D3DShaderLibs/NSBShaderLib", "DX9 Release|Win32"),
    ("NiBinaryShaderLib", "ToolLibs/D3DShaderLibs/NiBinaryShaderLib", "DX9 Release|Win32"),
    ("NiD3DXEffectShaderLib", "ToolLibs/D3DShaderLibs/NiD3DXEffectShaderLib", "DX9 Release|Win32"),
]


class GamebryoSourceSubsetTests(unittest.TestCase):
    def test_port_library_list_matches_retained_source_tree(self):
        source = PORT.read_text(encoding="utf-8")
        actual = re.findall(
            r"\('([^']+)',\s*\('([^']+)',\s*'([^']+)'\)\)",
            source,
        )
        self.assertEqual(actual, EXPECTED_LIBRARIES)

    def test_each_retained_library_has_its_project_manifest(self):
        for name, relative_path, configuration in EXPECTED_LIBRARIES:
            with self.subTest(library=name):
                library = SOURCE / relative_path
                self.assertTrue(library.is_dir(), relative_path)
                project_dir = library / "Win32/VC71"
                projects = list(project_dir.glob("*.vcproj"))
                self.assertEqual(len(projects), 1, relative_path)
                project = projects[0].read_text(encoding="Windows-1252")
                self.assertIn(f'Name="{configuration}"', project)

    def test_only_build_library_trees_and_license_remain(self):
        self.assertEqual(
            {path.name for path in SOURCE.iterdir()},
            {"CoreLibs", "ToolLibs", "license.txt"},
        )
        self.assertEqual(
            {path.name for path in (SOURCE / "CoreLibs").iterdir()},
            {
                "NiSystem", "NiMain", "NiAnimation", "NiCollision",
                "NiParticle", "NiOldParticle", "NiDX9Renderer",
            },
        )
        shader_root = SOURCE / "ToolLibs/D3DShaderLibs"
        self.assertEqual(
            {path.name for path in shader_root.iterdir()},
            {"NSBShaderLib", "NiBinaryShaderLib", "NiD3DXEffectShaderLib"},
        )
        self.assertTrue((SOURCE / "license.txt").is_file())

    def test_ps2_source_is_not_retained(self):
        self.assertFalse(any(path.name == "PS2" for path in SOURCE.rglob("PS2")))


if __name__ == "__main__":
    unittest.main()
