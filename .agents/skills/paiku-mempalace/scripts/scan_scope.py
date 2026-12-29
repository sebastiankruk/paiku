#!/usr/bin/env python3
# Copyright (C) 2026 Sebastian Ryszard Kruk (dev@kruk.me)
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published
# by the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.
"""Scan paiku repository and resolve MemPalace scopes under wing 'paiku'."""

import fnmatch
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import yaml

WING = "paiku"
SKIP_EXTENSIONS = {
  ".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".svg",
  ".pyc", ".bin", ".tar", ".gz", ".zip", ".dump", ".db",
}
FAST_PRUNE_DIRS = {
  "node_modules", ".git", ".venv", "dist", "build", "__pycache__",
  ".pytest_cache", ".mypy_cache", ".ruff_cache", ".codegraph",
  ".paiku-mempalace", "flask_session", "instance",
}


def should_exclude(rel_path: str, patterns: list[str]) -> bool:
  """Return True if *rel_path* matches any exclusion pattern."""
  norm = rel_path.replace("\\", "/")
  name = Path(norm).name
  for pattern in patterns:
    p = pattern.replace("\\", "/")
    if fnmatch.fnmatch(norm, p) or fnmatch.fnmatch(name, p):
      return True
    token = p.strip("*/")
    if token and f"/{token}/" in f"/{norm}/":
      return True
    if token and fnmatch.fnmatch(name, token):
      return True
  return False


def get_version(root: Path) -> str:
  """Read canonical project version from pyproject.toml."""
  pyproject = root / "pyproject.toml"
  if pyproject.exists():
    match = re.search(r'^version\s*=\s*"([^"]+)"', pyproject.read_text(encoding="utf-8"), re.MULTILINE)
    if match:
      return match.group(1)
  return "0.19.0"


def load_config(root: Path) -> dict[str, Any]:
  """Load .paiku-mempalace-scope.yaml."""
  cfg_path = root / ".paiku-mempalace-scope.yaml"
  if not cfg_path.exists():
    return {}
  data = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
  return data if isinstance(data, dict) else {}


def resolve_scopes(root: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
  """Resolve project and conversation scopes for wing 'paiku'."""
  cfg = load_config(root)
  wing = str(cfg.get("wing", WING))
  if wing != WING:
    raise ValueError(f"Expected MemPalace wing '{WING}', got '{wing}' — refusing cross-wing configuration.")
  excludes: list[str] = list(cfg.get("exclude", []))
  version = get_version(root)

  project_scopes: list[dict[str, Any]] = []
  for scope in cfg.get("scopes", []):
    target = root / scope
    if not target.exists():
      continue
    if target.is_file():
      rel = str(target.relative_to(root))
      if not should_exclude(rel, excludes):
        project_scopes.append({"path": rel, "type": "file", "mode": "projects", "count": 1, "files": [rel]})
      continue
    files: list[str] = []
    for dirpath, dirnames, filenames in os.walk(target):
      dirnames[:] = [
        d for d in sorted(dirnames)
        if d not in FAST_PRUNE_DIRS and not should_exclude(str((Path(dirpath) / d).relative_to(root)), excludes)
      ]
      for fname in sorted(filenames):
        item = Path(dirpath) / fname
        if item.suffix.lower() in SKIP_EXTENSIONS:
          continue
        rel = str(item.relative_to(root))
        if not should_exclude(rel, excludes):
          files.append(rel)
    if files:
      project_scopes.append({"path": scope, "type": "dir", "mode": "projects", "count": len(files), "files": files})

  convos_scopes: list[dict[str, Any]] = []
  for scope in cfg.get("convos_scopes", [".context/ai-memory"]):
    base = root / scope
    target = base / version if (base / version).exists() else base
    if not target.exists():
      continue
    conv_files: list[str] = []
    for dirpath, dirnames, filenames in os.walk(target):
      dirnames[:] = [d for d in sorted(dirnames) if d != "archive"]
      for fname in sorted(filenames):
        if not fname.endswith(".md"):
          continue
        rel = str((Path(dirpath) / fname).relative_to(root))
        if not should_exclude(rel, excludes):
          conv_files.append(rel)
    if conv_files:
      convos_scopes.append({
        "path": str(target.relative_to(root)),
        "type": "dir",
        "mode": "convos",
        "version": version,
        "count": len(conv_files),
        "files": conv_files,
      })

  return project_scopes, convos_scopes, version


def main() -> None:
  """Generate .paiku-mempalace/scope_manifest.json."""
  root = Path.cwd()
  project_scopes, convos_scopes, version = resolve_scopes(root)
  state_dir = root / ".paiku-mempalace"
  state_dir.mkdir(parents=True, exist_ok=True)
  manifest = {
    "version": version,
    "wing": WING,
    "project_scopes": project_scopes,
    "convos_scopes": convos_scopes,
  }
  manifest_path = state_dir / "scope_manifest.json"
  manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
  if "--json" in sys.argv:
    print(json.dumps(manifest, indent=2))
    return
  print(f"Paiku MemPalace scope manifest written: {manifest_path.relative_to(root)} (wing={WING}, version={version})")
  print(f"  Project scopes: {len(project_scopes)} ({sum(s['count'] for s in project_scopes)} files)")
  print(f"  Convos scopes:  {len(convos_scopes)} ({sum(s['count'] for s in convos_scopes)} files)")


if __name__ == "__main__":
  main()
