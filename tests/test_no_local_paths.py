# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""No tracked file names a local home directory or a session scratch path (review 2026-11-18).

Research notes were copied in with absolute paths of the machine they were written on; those must
not be published. The patterns are assembled at run time so that this file does not match them.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
LOCAL_PATH_RE = re.compile("|".join(re.escape(p) for p in ("/" + "home/", "/tmp/" + "claude")))


def _tracked_files() -> list[Path]:
    git = shutil.which("git")
    if git is None or not (ROOT / ".git").exists():
        pytest.skip("not a git checkout")
    out = subprocess.run(  # fixed argv, no shell
        [git, "-C", str(ROOT), "ls-files", "-z"], capture_output=True, check=True
    ).stdout.decode()
    return [ROOT / name for name in out.split("\0") if name]


def test_no_local_paths_in_tracked_files() -> None:
    hits: list[str] = []
    for path in _tracked_files():
        if path.name == "uv.lock" or not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if LOCAL_PATH_RE.search(line):
                hits.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()[:80]}")
    assert not hits, "local paths in tracked files:\n" + "\n".join(hits)
