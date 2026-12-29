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
# encoding: utf-8


import base64

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


def _get_key(tenant_id:int) -> bytes:
  """Creates encryption key based on tenant information

  Args:
      tenant_id (int): tenant reference

  Returns:
      str: encryption key
  """
  from sqlalchemy.orm.exc import MultipleResultsFound, NoResultFound

  from app.models.tenant import ProfileModel

  def __get_kdf() -> PBKDF2HMAC:
    from flask import current_app

    return PBKDF2HMAC(
      algorithm=hashes.SHA256(),
      length=32,
      salt=current_app.config['SECURITY_PASSWORD_SALT'],
      iterations=390000,
    )

  try:
    uuid = ProfileModel.query.filter_by(id = tenant_id).one().tenant_uuid
  except (NoResultFound, MultipleResultsFound):
    uuid = 'x'

  return base64.urlsafe_b64encode(__get_kdf().derive(uuid.encode('utf-8')))

def encrypt_secret(tenant_id:int, secret:str) -> str:
  """AES encrypts given secret with tenant-based key

  Args:
      tenant_id (int): tenant reference
      secret (str): secret to be encrypted

  Returns:
      str: encrypted secret
  """
  f = Fernet(_get_key(tenant_id))

  return f.encrypt(secret.encode('utf-8')).decode()

def decrypt_secret(tenant_id:int, secret_enc:str) -> str:
  """AES decrypts given secret with tenant-based key, cached per request context."""
  from flask import g, has_request_context

  cache_key = (tenant_id, secret_enc)
  if has_request_context():
    cache = getattr(g, '_paiku_dec_cache', None)
    if cache is None:
      cache = {}
      g._paiku_dec_cache = cache
    if cache_key in cache:
      return cache[cache_key]

  f = Fernet(_get_key(tenant_id))

  dec = None
  try:
    dec = f.decrypt(secret_enc.encode('utf-8')).decode()
  except Exception as e:  # pylint: disable=broad-except
    import logging
    logging.error("Could not decrypt secret for tenant: %s\n%s", tenant_id, e)

  if has_request_context() and dec is not None:
    g._paiku_dec_cache[cache_key] = dec

  return dec
