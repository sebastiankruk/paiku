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
"""Build standalone paiku-cli wheel, sdist, zipapp (paiku.pyz), and SHA256SUMS.txt."""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipapp
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CLI_DIR = REPO_ROOT / 'cli'
OUT_DIR = REPO_ROOT / 'dist' / 'cli'


def read_cli_version(cli_dir: Path = CLI_DIR) -> str:
  with (cli_dir / 'pyproject.toml').open('rb') as f:
    return str(tomllib.load(f)['project']['version'])


def _bundle_templates(repo_root: Path, pkg_dest: Path) -> None:
  tpl = pkg_dest / '_templates'
  for rel in (
    'docker-compose.yml',
    'docker-compose.prebuilt.yml',
    'docker-compose.monitoring.yml',
    '.env.example',
    'paiku.toml',
    'deploy/nginx.conf',
    'deploy/otel-collector-local.yaml',
  ):
    src = repo_root / rel
    if src.is_file():
      dst = tpl / rel
      dst.parent.mkdir(parents=True, exist_ok=True)
      shutil.copy2(src, dst)


def build_all(cli_dir: Path = CLI_DIR, out_dir: Path = OUT_DIR) -> list[Path]:
  version = read_cli_version(cli_dir)
  out_dir.mkdir(parents=True, exist_ok=True)
  for item in out_dir.iterdir():
    if item.is_file():
      item.unlink()
    elif item.is_dir():
      shutil.rmtree(item)

  artifacts: list[Path] = []
  with tempfile.TemporaryDirectory(prefix='paiku_cli_stage_') as tmp:
    staged = Path(tmp) / 'cli'
    shutil.copytree(cli_dir, staged, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '*.egg-info', 'build'))
    _bundle_templates(cli_dir.parent, staged / 'paiku_cli')

    res = subprocess.run(
      [sys.executable, '-m', 'build', '--outdir', str(out_dir), str(staged)],
      capture_output=True, text=True, check=False,
    )
    if res.returncode != 0:
      raise RuntimeError(f'python -m build failed:\n{res.stdout}\n{res.stderr}')
    for f in sorted(out_dir.iterdir()):
      if f.suffix in ('.whl', '.gz'):
        artifacts.append(f)

    pyz_stage = Path(tmp) / 'pyz'
    pyz_stage.mkdir()
    shutil.copytree(staged / 'paiku_cli', pyz_stage / 'paiku_cli', ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    pyz_path = out_dir / 'paiku.pyz'
    zipapp.create_archive(pyz_stage, target=pyz_path, interpreter='/usr/bin/env python3', main='paiku_cli.main:main', compressed=True)
    os.chmod(pyz_path, 0o755)
    artifacts.append(pyz_path)

  sums = out_dir / 'SHA256SUMS.txt'
  lines = [f'{hashlib.sha256(a.read_bytes()).hexdigest()}  {a.name}' for a in sorted(artifacts, key=lambda p: p.name)]
  sums.write_text('\n'.join(lines) + '\n', encoding='utf-8')
  print(f'OK: built paiku-cli {version} ({len(artifacts)} artifacts + SHA256SUMS.txt) in {out_dir}')
  return [*artifacts, sums]


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('--out-dir', type=Path, default=OUT_DIR)
  args = parser.parse_args()
  build_all(out_dir=args.out_dir.resolve())
  return 0


if __name__ == '__main__':
  sys.exit(main())
