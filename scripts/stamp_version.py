#!/usr/bin/env python3
"""Stamp the release version and GitHub repo into ytdl.py (used by the release workflow).

Usage:  python scripts/stamp_version.py <version> <owner/repo>
"""
import re
import sys
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit("usage: stamp_version.py <version> <owner/repo>")

version, repo = sys.argv[1], sys.argv[2]
if not re.fullmatch(r"\d+(\.\d+){0,3}([-+][0-9A-Za-z.\-+]+)?", version):
    sys.exit(f"'{version}' doesn't look like a version number (expected e.g. 1.2.3)")
if not re.fullmatch(r"[\w.\-]+/[\w.\-]+", repo):
    sys.exit(f"'{repo}' doesn't look like owner/repo")

path = Path(__file__).resolve().parent.parent / "ytdl.py"
text = path.read_text(encoding="utf-8")

text, n_version = re.subn(r'^APP_VERSION = ".*"$', lambda m: f'APP_VERSION = "{version}"', text, flags=re.M)
text, n_repo = re.subn(r'^GITHUB_REPO = ".*"$', lambda m: f'GITHUB_REPO = "{repo}"', text, flags=re.M)
if n_version != 1 or n_repo != 1:
    sys.exit("Couldn't find the APP_VERSION / GITHUB_REPO lines in ytdl.py")

path.write_text(text, encoding="utf-8")
print(f"Stamped version {version} and repo {repo} into {path.name}")
