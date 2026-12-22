#!/usr/bin/env python3
"""Compile and run the standalone UTF-8 codec regression test with the host C++ compiler."""

from __future__ import annotations

import os
from pathlib import Path
import shlex
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "tools" / "localization" / "test_utf8_codec.cpp"


def main() -> int:
    compiler = shlex.split(os.environ.get("CXX", "c++"))
    with tempfile.TemporaryDirectory(prefix="pirates-utf8-test-") as directory:
        executable = Path(directory) / "utf8-codec-test"
        command = compiler + [
            "-std=c++23",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-I",
            str(ROOT / "src"),
            str(SOURCE),
            "-o",
            str(executable),
        ]
        subprocess.run(command, check=True)
        subprocess.run([str(executable)], check=True)
    print("UTF-8 codec tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
