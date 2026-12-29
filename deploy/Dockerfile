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
#
# Multi-stage production image: compilers stay in `builder`; runtime runs non-root.

FROM python:3.12-slim AS builder

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    libxml2-dev \
    libxslt1-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /usr/src/app
COPY requirements.txt ./
RUN pip wheel --no-cache-dir --wheel-dir /wheels -r requirements.txt

FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    libxml2 \
    libxslt1.1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -u 10001 -m -s /bin/bash paiku

WORKDIR /usr/src/app
COPY requirements.txt ./

RUN --mount=type=bind,from=builder,source=/wheels,target=/mnt/wheels \
    pip install --no-cache-dir --no-index --find-links=/mnt/wheels -r requirements.txt && \
    rm -f requirements.txt && \
    find /usr/local/lib/python3.12 -name '__pycache__' -type d -prune -exec rm -rf {} + && \
    find /usr/local/lib/python3.12 -name '*.pyc' -delete

COPY --chown=paiku:paiku app app/
COPY --chown=paiku:paiku migrations migrations/
COPY --chown=paiku:paiku setup/db setup/db/
COPY --chown=paiku:paiku costs costs/
COPY --chown=paiku:paiku scripts/apply_db_ddl.py scripts/apply_db_ddl.py
COPY --chown=paiku:paiku paiku.toml pyproject.toml version.py revision.py wsgi.py ./

RUN mkdir -p /usr/src/app/instance /var/log/paiku /tmp/paiku_sessions && \
    chown -R paiku:paiku /usr/src/app/instance /var/log/paiku /tmp/paiku_sessions && \
    python -m compileall -q app migrations scripts >/dev/null 2>&1 || true

COPY deploy/wait-for-postgres.sh /usr/local/bin/wait-for-postgres.sh
COPY deploy/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod 0755 /usr/local/bin/wait-for-postgres.sh /usr/local/bin/docker-entrypoint.sh

ARG APP_VERSION=dev
ARG PAIKU_REVISION=unknown
ENV APP_VERSION=$APP_VERSION \
    PAIKU_REVISION=$PAIKU_REVISION \
    FLASK_APP=wsgi:APP \
    HOME=/home/paiku \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LOGGING_FILE=/var/log/paiku/paiku.log \
    SESSION_FILE_DIR=/tmp/paiku_sessions

EXPOSE 5000
USER paiku

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://127.0.0.1:5000/healthz || exit 1

ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--threads", "4", "--timeout", "60", "--access-logfile", "-", "--error-logfile", "-", "wsgi:APP"]
