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
"""
app/tenant/models.py

SQLAlchemy DB models for Tenant
"""
from flask_login import LoginManager, UserMixin
from sqlalchemy import func, text
from werkzeug.security import check_password_hash, generate_password_hash

from app.models import DB

login = LoginManager()

class __TenantModel:
    __table_args__ = {"schema": 'tenant'}

class ProfileModel(__TenantModel, DB.Model):
    __tablename__ = 'profile'

    id = DB.Column(DB.Integer, DB.Identity(), primary_key=True)
    tenant_uuid = DB.Column(DB.String(36), unique=True, nullable=False)
    active_since = DB.Column(DB.TIMESTAMP, nullable=True)
    active_until = DB.Column(DB.TIMESTAMP, nullable=True)
    is_demo = DB.Column(DB.Boolean, nullable=False, server_default='False')
    # tracking updates
    update_ts = DB.Column(DB.TIMESTAMP, nullable=False, server_default=func.now(), server_onupdate=func.now()) #  When we update this record

    @classmethod
    def get_tenant_uuid(cls, tenant_id) -> str:
        t = cls.query.filter_by(id=tenant_id).first()
        return t.tenant_uuid if t is not None else None

    @classmethod
    def is_demo_tenant(cls, tenant_id:int) -> bool:
        t = cls.query.filter_by(id=tenant_id).first()
        return t is not None and t.is_demo

    @classmethod
    def get_demo_tenant(cls):
        """Will return demo tenant.
        It will call app.demo.create_demo_tenant() if currently no demo tenant is available.
        """
        demo_tenant = cls.query.filter_by(is_demo=True).one_or_none()
        if demo_tenant is None:
            from app.demo import create_demo_tenant
            demo_tenant = create_demo_tenant()
        return demo_tenant


def _public_url(path: str) -> str:
  """Build an absolute URL strictly from configured PUBLIC_URL."""
  from flask import current_app
  base = str(current_app.config.get('PUBLIC_URL', '') or '').rstrip('/')
  if not base:
    from flask import url_for
    return url_for('index_page', _external=True).rstrip('/') + '/' + path.lstrip('/')
  return f"{base}/{path.lstrip('/')}"


class UserModel(UserMixin, __TenantModel, DB.Model):
  __tablename__ = 'user'

  id = DB.Column(DB.Integer, DB.Identity(), primary_key=True)
  tenant_id = DB.Column(DB.Integer, DB.ForeignKey(ProfileModel.id))
  login = DB.Column(DB.String(50), nullable=False)
  password_hash = DB.Column(DB.String(200), nullable=False)
  email = DB.Column(DB.String(100), unique=True, nullable=False)
  is_admin = DB.Column(DB.Boolean, nullable=False, server_default='False')
  is_disabled = DB.Column(DB.Boolean, nullable=False, server_default='False')
  # tracking updates
  create_ts = DB.Column(DB.TIMESTAMP, nullable=False, server_default=func.now(), server_onupdate=func.now()) #  When we created this record
  update_ts = DB.Column(DB.TIMESTAMP, nullable=False, server_default=func.now(), server_onupdate=func.now()) #  When we update this record

  def set_password(self, password:str) -> None:
    """Set password in hashed form

    Args:
        password (str): original value of password before being hashed ans stored that way
    """
    self.password_hash = generate_password_hash(password)

  def check_password(self, password:str) -> bool:
    """Verify *password* against the stored hash (no demo bypass)."""
    return check_password_hash(self.password_hash, password)

  def init_password_reset(self,
                          email_template='email/reset_password.html',
                          subject="[Paiku] Reset hasła") -> None:
    """Call to initialize password reset for this user."""
    from flask import render_template, url_for

    from app.email import send_email
    from app.fn import generate_reset_token

    token = generate_reset_token(self)
    reset_url = _public_url(url_for('profile.complete_reset_password', token=token, _external=False))
    html = render_template(email_template, url=reset_url)
    send_email(self.email, subject, html)

  def send_confirmation_email(self) -> None:
    """Send confirmation email for first user in the newly created tenant."""
    from flask import render_template, url_for

    from app.email import send_email
    from app.fn import generate_confirmation_token

    token = generate_confirmation_token(self.email)
    confirm_url = _public_url(url_for('profile.confirm_email', token=token, _external=False))
    html = render_template('email/activate.html', url=confirm_url)
    subject = "[Paiku] Potwierdź swoją rejestrację"
    send_email(self.email, subject, html)


  def init_new_user(self) -> None:
    """Sends email for confirming new user to be created within existing tenant
    """
    self.init_password_reset(email_template='email/activate.html',
                             subject="[Paiku] Potwierdź swoją rejestrację")

class PowerModel(__TenantModel, DB.Model):
    __tablename__ = 'power'

    id = DB.Column(DB.Integer, DB.Identity(), primary_key=True)
    tenant_id = DB.Column(DB.Integer, DB.ForeignKey(ProfileModel.id))
    peak_value = DB.Column(DB.Float, nullable=False, doc='moc szczytowa')
    vstorage_coef = DB.Column(DB.Float, nullable=False)
    valid_from = DB.Column(DB.TIMESTAMP, nullable=False)
    valid_to = DB.Column(DB.TIMESTAMP, nullable=True)
    # tracking updates
    create_ts = DB.Column(DB.TIMESTAMP, nullable=False, server_default=func.now(), server_onupdate=func.now()) #  When we created this record
    update_ts = DB.Column(DB.TIMESTAMP, nullable=False, server_default=func.now(), server_onupdate=func.now()) #  When we update this record


class PasswordResetTokenModel(__TenantModel, DB.Model):
  __tablename__ = 'password_reset_token'

  id = DB.Column(DB.Integer, DB.Identity(), primary_key=True)
  user_id = DB.Column(DB.Integer, DB.ForeignKey(UserModel.id))
  token = DB.Column(DB.String(32), unique=True, nullable=False)
  expiration_date = DB.Column(DB.DateTime,
                              nullable=False,
                              server_default=func.now()+text("INTERVAL '2 HOUR'"),
                              server_onupdate=func.now()+text("INTERVAL '2 HOUR'"))

@login.user_loader
def load_user(uid):
  return UserModel.query.filter_by(id=int(uid)).first()
