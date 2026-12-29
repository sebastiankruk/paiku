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
"""Docker Compose lifecycle helpers for paiku-cli (stdlib only)."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def resolve_compose_file(instance_dir: Path, explicit: Path | None = None) -> Path:
  if explicit is not None:
    return explicit
  for name in ('docker-compose.prebuilt.yml', 'docker-compose.yml'):
    candidate = instance_dir / name
    if candidate.exists():
      return candidate
  return instance_dir / 'docker-compose.prebuilt.yml'


def compose_cmd(
    instance_dir: Path,
    args: list[str],
    compose_file: Path | None = None,
    env_file: Path | None = None,
    project: str | None = None,
    monitoring: bool = False,
) -> list[str]:
  docker_bin = shutil.which('docker') or 'docker'
  cmd = [docker_bin, 'compose']
  if project:
    cmd.extend(['-p', project])
  env_path = env_file or (instance_dir / '.env')
  if env_path.exists():
    cmd.extend(['--env-file', str(env_path)])
  cmd.extend(['-f', str(resolve_compose_file(instance_dir, compose_file))])
  if monitoring and (instance_dir / 'docker-compose.monitoring.yml').exists():
    cmd.extend(['-f', str(instance_dir / 'docker-compose.monitoring.yml')])
  cmd.extend(args)
  return cmd


def run_compose(
    instance_dir: Path,
    args: list[str],
    compose_file: Path | None = None,
    env_file: Path | None = None,
    project: str | None = None,
    monitoring: bool = False,
) -> int:
  cmd = compose_cmd(instance_dir, args, compose_file=compose_file, env_file=env_file, project=project, monitoring=monitoring)
  return subprocess.run(cmd, cwd=str(instance_dir), check=False).returncode


def backup_db(instance_dir: Path, output_path: Path, compose_file: Path | None = None, env_file: Path | None = None) -> int:
  cmd = compose_cmd(
    instance_dir,
    ['exec', '-T', 'postgres', 'pg_dump', '-U', 'pvuser', '-Fc', 'pvstats'],
    compose_file=compose_file,
    env_file=env_file,
  )
  output_path.parent.mkdir(parents=True, exist_ok=True)
  with output_path.open('wb') as out:
    return subprocess.run(cmd, cwd=str(instance_dir), stdout=out, check=False).returncode
