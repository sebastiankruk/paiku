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
"""Email sending helper using Flask-Mail via the active application context."""
from flask import current_app
from flask_mail import Message


def send_email(to, subject, template):
  """Send an HTML email using the configured Flask-Mail extension.

  Args:
      to (str): Recipient email address.
      subject (str): Email subject.
      template (str): Rendered HTML email body.
  """
  mail = current_app.extensions['mail']
  msg = Message(
      subject,
      recipients=[to],
      html=template,
      sender=current_app.config['MAIL_DEFAULT_SENDER'],
  )
  mail.send(msg)
