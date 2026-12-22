# Gamebryo 1.2.2 source subset

This directory retains the Gamebryo source required by the project's current modern build. The full vendor SDK distribution is not needed.

The retained source tree contains the ten libraries listed in `tools/gamebryo/port.py`:

- `source/CoreLibs/NiSystem`
- `source/CoreLibs/NiMain`
- `source/CoreLibs/NiAnimation`
- `source/CoreLibs/NiCollision`
- `source/CoreLibs/NiParticle`
- `source/CoreLibs/NiOldParticle`
- `source/CoreLibs/NiDX9Renderer`
- `source/ToolLibs/D3DShaderLibs/NSBShaderLib`
- `source/ToolLibs/D3DShaderLibs/NiBinaryShaderLib`
- `source/ToolLibs/D3DShaderLibs/NiD3DXEffectShaderLib`

The source files, headers and Visual C++ project files inside these ten library directories are retained. The PS2-specific subdirectories are omitted because `tools/gamebryo/port.py prepare` excludes directories named `PS2` when preparing its build tree.

`tools/gamebryo/port.py prepare` copies exactly these ten library directories into the build tree. Its project reader obtains source lists, definitions and include directories from the retained project files. The 96-file `port.patch` and the Linux-specific patch apply only to these libraries.

The unused SDK binaries, samples, documentation, installers, tools and unrelated libraries/renderers are not included. They are not inputs to the current Arch Linux build.

The original `source/license.txt` is retained. This is a reduced source subset for this project, not a complete redistributable Gamebryo SDK.
