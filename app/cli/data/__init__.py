#!/usr/bin/env python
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
# encoding: utf-8

import logging

import click
from flask import Blueprint

BP = Blueprint('data', __name__) #, url_prefix='/data')

@BP.cli.command('initdb')
def create_tables():
    from app.models import DB
    logging.debug("Initializing DB")
    DB.create_all()

@BP.cli.command('sync')
@click.argument('tenant')                       # [REQUIRED] UUID of the tenant
@click.argument('init', required=False)         # set start date to first day from SolarEdge
@click.argument('start', required=False)        # date of the oldest data to sync
@click.argument('end', required=False)          # date of the newest data to sync
def sync(tenant:str, init:bool=False, start:str=None, end:str=None):
    from app.sync import PVStatsSync

    logging.debug(f"{'RESYNCING' if init else 'Syncing'} data for tenant %s", tenant)

    PVStatsSync(tenant_uuid=tenant).sync(start, end, init)

@BP.cli.command('schedule_syncs')
@click.argument('tenant_uuid', required=False)  #  UUID of the tenant
@click.argument('init', required=False)            # set start date to first day from SolarEdge
def schedule_syncs(tenant_uuid:str=None, init:bool=False):
    from app.sync import PVStatsSync

    cnt: int = PVStatsSync.schedule_syncs(tenant_uuid, init)
    logging.debug(f"Scheduled %d {'RESYNCs' if init else 'syncs'} for tenant %s", cnt, tenant_uuid)

@BP.cli.command('run_sync')
def run_sync():
    from app.sync import PVStatsSync

    logging.debug("Running scheduled sync")
    PVStatsSync.run_sync()

@BP.cli.command('update_calculations')
@click.argument('tenant_id', type=int, required=False)          #  internal ID of the tenant
@click.argument('recalculate', type=bool, required=False)       #  should we start from scratch - only available when tenant is selected
@click.argument('recalculate_since', required=False)            #  Date we should sync from
def update_calculations(tenant_id:int=None, recalculate:bool=False, recalculate_since=None):
    from app.db import sync_calculations

    sync_calculations(tenant_id=tenant_id, recalculate=recalculate, recalculate_since=recalculate_since)

@BP.cli.command('get_password_hash')
@click.argument('password', required=True)
def get_password_hash(password:str)->str:
    from werkzeug.security import generate_password_hash
    print(generate_password_hash(password))


@BP.cli.command('load_tariffs')
@click.option('--tenant-id', type=int, default=None, help='Load tariffs for a single tenant ID.')
@click.option('--seed-path', type=click.Path(exists=True), default=None, help='Override path to tariffs_seed.json.')
def load_tariffs(tenant_id: int | None = None, seed_path: str | None = None):
    """Load validated historical tariff periods without overwriting user-edited or confirmed rows."""
    from app.costs_engine import load_tariffs_seed

    summary = load_tariffs_seed(tenant_id=tenant_id, seed_path=seed_path)
    click.echo(f"Inserted: {summary['inserted']}, skipped: {summary['skipped']}")
    for reason in summary['reasons']:
        click.echo(f"  - {reason}")


def _check_encrypted_fields(tenant_id: int, fields: list[tuple[str, str | None]]) -> tuple[str, list[str]]:
    """Verify non-empty encrypted columns decrypt cleanly without exposing values."""
    from app.enc import decrypt_secret

    populated = [(name, raw) for name, raw in fields if raw]
    if not populated:
        return 'EMPTY', []
    failed: list[str] = []
    for name, raw in populated:
        if decrypt_secret(tenant_id, raw) is None:
            failed.append(name)
    if failed:
        return 'FAIL', failed
    return 'OK', []


@BP.cli.command('verify_secrets')
@click.option('--tenant-id', type=int, default=None, help='Check a single tenant ID.')
def verify_secrets(tenant_id: int | None = None) -> None:
    """Read-only check that stored tenant secrets decrypt under the active salt.

    Prints only status codes, auth_mode, field names, and summary counts; never
    prints credentials, logins, tokens, API keys, or tenant UUIDs.
    """
    from app.models.service import EnergaModel, SolaredgeModel
    from app.models.tenant import ProfileModel

    query = ProfileModel.query.order_by(ProfileModel.id.asc())
    if tenant_id is not None:
        query = query.filter_by(id=tenant_id)
    tenants = query.all()

    if tenant_id is not None and not tenants:
        click.echo(f"Tenant {tenant_id} not found.", err=True)
        raise SystemExit(1)

    decrypt_ok = 0
    decrypt_fail = 0
    solaredge_legacy = 0

    for tenant in tenants:
        tid = tenant.id
        energa = EnergaModel.query.filter_by(tenant_id=tid).first()
        if energa is None:
            energa_status = 'MISSING'
        else:
            e_state, e_failed = _check_encrypted_fields(tid, [('password', energa._password)])
            if e_state == 'OK':
                decrypt_ok += 1
                energa_status = 'OK'
            elif e_state == 'FAIL':
                decrypt_fail += 1
                energa_status = f"FAIL({','.join(e_failed)})"
            else:
                energa_status = 'EMPTY'

        se = SolaredgeModel.query.filter_by(tenant_id=tid).first()
        if se is None:
            se_status = 'MISSING'
        elif se.auth_mode == 'v1_legacy':
            solaredge_legacy += 1
            se_status = 'LEGACY(v1_legacy)'
        else:
            if se.auth_mode == 'api_key':
                se_fields = [('api_key', se._api_key)]
            elif se.auth_mode == 'oauth':
                se_fields = [
                    ('client_secret', se._client_secret),
                    ('refresh_token', se._refresh_token),
                    ('access_token', se._access_token),
                ]
            else:
                se_fields = [
                    ('api_key', se._api_key),
                    ('client_secret', se._client_secret),
                    ('refresh_token', se._refresh_token),
                    ('access_token', se._access_token),
                ]
            s_state, s_failed = _check_encrypted_fields(tid, se_fields)
            if s_state == 'OK':
                decrypt_ok += 1
                se_status = f"OK({se.auth_mode})"
            elif s_state == 'FAIL':
                decrypt_fail += 1
                se_status = f"FAIL({se.auth_mode}:{','.join(s_failed)})"
            else:
                se_status = f"EMPTY({se.auth_mode})"

        click.echo(f"tenant_id={tid} energa={energa_status} solaredge={se_status}")

    click.echo(
        f"Summary: checked={len(tenants)} decrypt_ok={decrypt_ok} "
        f"decrypt_fail={decrypt_fail} solaredge_legacy={solaredge_legacy}"
    )
    if decrypt_fail > 0:
        raise SystemExit(1)
