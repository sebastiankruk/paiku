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
"""Main CLI entrypoints for `paiku`, `paiku-installer`, and `paikupresync`."""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from paiku_cli import __version__
from paiku_cli.compose_ops import backup_db, run_compose
from paiku_cli.env_ops import REQUIRED_SECRETS, configure_env, mask_secret, stage_templates
from paiku_cli.presync import check_instance


def _run_installer(args: argparse.Namespace) -> int:
  target_dir = Path(args.dir).resolve()
  env_path = Path(args.env_file) if args.env_file else (target_dir / '.env')
  non_interactive = bool(getattr(args, 'non_interactive', False))

  public_url = args.public_url or 'http://127.0.0.1:8085/'
  web_port = int(args.web_port or 8085)
  pg_port = int(args.postgres_port or 5435)
  oo_port = int(args.openobserve_port or 5085)
  se_cid = args.solaredge_client_id or ''
  se_sec = args.solaredge_client_secret or ''

  if not non_interactive and sys.stdin.isatty():
    public_url = input(f'Public URL [{public_url}]: ').strip() or public_url
    web_port = int(input(f'Web port [{web_port}]: ').strip() or web_port)
    pg_port = int(input(f'PostgreSQL host port [{pg_port}]: ').strip() or pg_port)
    oo_port = int(input(f'OpenObserve host port [{oo_port}]: ').strip() or oo_port)
    se_cid = input('SolarEdge V2 OAuth Client ID (optional): ').strip()
    se_sec = input('SolarEdge V2 OAuth Client Secret (optional): ').strip()

  stage_templates(target_dir)
  result = configure_env(
    env_path,
    public_url=public_url,
    web_port=web_port,
    postgres_port=pg_port,
    openobserve_port=oo_port,
    solaredge_client_id=se_cid,
    solaredge_client_secret=se_sec,
    rotate_secrets=bool(getattr(args, 'rotate_secrets', False)),
  )
  print(f'OK: configured Paiku instance at {target_dir} ({env_path}, mode 0600)')
  for key in REQUIRED_SECRETS:
    print(f'  {key}: {mask_secret(result.get(key))}')
  return 0


def _build_parser() -> argparse.ArgumentParser:
  parser = argparse.ArgumentParser(prog='paiku', description='Multi-instance CLI wrapper for paiku deployments.')
  parser.add_argument('--version', action='version', version=f'paiku-cli {__version__}')
  parser.add_argument('--installer', action='store_true', help='Run interactive setup wizard')
  sub = parser.add_subparsers(dest='command')

  def add_common(p: argparse.ArgumentParser) -> None:
    p.add_argument('--dir', '-C', default='.')
    p.add_argument('--project', '-p', default=None)
    p.add_argument('--compose-file', '-f', default=None)
    p.add_argument('--env-file', default=None)

  for name, help_txt in (
    ('start', 'Start paiku services'),
    ('stop', 'Stop paiku services'),
    ('restart', 'Restart paiku services'),
    ('status', 'Show service status'),
    ('logs', 'Tail service logs'),
    ('upgrade', 'Pull images and upgrade instance'),
  ):
    sp = sub.add_parser(name, help=help_txt)
    add_common(sp)
    if name == 'start':
      sp.add_argument('--monitoring', action='store_true', help='Also start OpenObserve + OTel Collector')
    if name == 'logs':
      sp.add_argument('--tail', type=int, default=100)

  p_inst = sub.add_parser('install', help='Run guided configuration installer')
  add_common(p_inst)
  p_inst.add_argument('--public-url', default=None)
  p_inst.add_argument('--web-port', type=int, default=None)
  p_inst.add_argument('--postgres-port', type=int, default=None)
  p_inst.add_argument('--openobserve-port', type=int, default=None)
  p_inst.add_argument('--solaredge-client-id', default=None)
  p_inst.add_argument('--solaredge-client-secret', default=None)
  p_inst.add_argument('--non-interactive', action='store_true')
  p_inst.add_argument('--rotate-secrets', action='store_true')

  p_bak = sub.add_parser('backup', help='Dump PostgreSQL database to custom dump file')
  add_common(p_bak)
  p_bak.add_argument('--output', '-o', type=Path, default=Path('paiku-backup.dump'))

  p_doc = sub.add_parser('doctor', help='Run deployment readiness diagnostics')
  add_common(p_doc)
  p_doc.add_argument('--url', default=None)

  p_mon = sub.add_parser('monitoring', help='Manage OpenObserve + OTel Collector')
  add_common(p_mon)
  p_mon.add_argument('action', choices=['start', 'stop', 'status'])

  p_ver = sub.add_parser('version', help='Print paiku-cli version')
  p_ver.set_defaults(command='version')

  p_sync = sub.add_parser('sync', help='Trigger scheduled ingest inside web container')
  add_common(p_sync)
  p_sync.add_argument('tenant_uuid', nargs='?', default=None)

  return parser


def main(argv: list[str] | None = None) -> int:
  parser = _build_parser()
  args = parser.parse_args(argv)
  if args.installer:
    return _run_installer(argparse.Namespace(
      dir='.', env_file=None, public_url=None, web_port=None, postgres_port=None,
      openobserve_port=None, solaredge_client_id=None, solaredge_client_secret=None,
      non_interactive=False, rotate_secrets=False,
    ))
  if not args.command:
    parser.print_help()
    return 0
  if args.command == 'version':
    print(__version__)
    return 0
  if args.command == 'install':
    return _run_installer(args)

  instance_dir = Path(args.dir).resolve()
  cf = Path(args.compose_file) if args.compose_file else None
  ef = Path(args.env_file) if args.env_file else None

  if args.command == 'start':
    return run_compose(instance_dir, ['up', '-d'], compose_file=cf, env_file=ef, project=args.project, monitoring=args.monitoring)
  if args.command == 'stop':
    return run_compose(instance_dir, ['down'], compose_file=cf, env_file=ef, project=args.project, monitoring=True)
  if args.command == 'restart':
    return run_compose(instance_dir, ['restart'], compose_file=cf, env_file=ef, project=args.project)
  if args.command == 'status':
    return run_compose(instance_dir, ['ps'], compose_file=cf, env_file=ef, project=args.project)
  if args.command == 'logs':
    return run_compose(instance_dir, ['logs', f'--tail={args.tail}'], compose_file=cf, env_file=ef, project=args.project)
  if args.command == 'upgrade':
    rc = run_compose(instance_dir, ['pull'], compose_file=cf, env_file=ef, project=args.project)
    if rc != 0:
      return rc
    return run_compose(instance_dir, ['up', '-d'], compose_file=cf, env_file=ef, project=args.project)
  if args.command == 'backup':
    return backup_db(instance_dir, args.output, compose_file=cf, env_file=ef)
  if args.command == 'doctor':
    errors, warnings = check_instance(instance_dir, env_file=ef, probe_url=args.url)
    for w in warnings:
      print(f'WARN: {w}')
    if errors:
      for e in errors:
        print(f'ERROR: {e}', file=sys.stderr)
      return 2
    print('OK: doctor checks passed.')
    return 0
  if args.command == 'monitoring':
    if not (instance_dir / 'docker-compose.monitoring.yml').exists():
      print('ERROR: docker-compose.monitoring.yml not found.', file=sys.stderr)
      return 1
    docker_bin = shutil.which('docker') or 'docker'
    sub_args = ['up', '-d'] if args.action == 'start' else ['down'] if args.action == 'stop' else ['ps']
    cmd = [docker_bin, 'compose', '-f', str(instance_dir / 'docker-compose.monitoring.yml'), *sub_args]
    return subprocess.run(cmd, cwd=str(instance_dir), check=False).returncode
  if args.command == 'sync':
    flask_args = ['exec', '-T', 'web', 'flask', 'data', 'schedule_syncs']
    if args.tenant_uuid:
      flask_args.append(args.tenant_uuid)
    return run_compose(instance_dir, flask_args, compose_file=cf, env_file=ef, project=args.project)
  return 1


def installer_main(argv: list[str] | None = None) -> int:
  args = list(sys.argv[1:] if argv is None else argv)
  return main(['install', *args])


def presync_main(argv: list[str] | None = None) -> int:
  from paiku_cli.presync import main as _presync
  return _presync(argv)
