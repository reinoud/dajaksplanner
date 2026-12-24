# Eigen stage zodat Dependabot het uv-image bijhoudt; het leest alleen FROM-regels.
FROM ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f AS uv

FROM python:3.14-slim@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0
ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_CACHE=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH=/opt/venv/bin:$PATH \
    FLASK_APP=app
# libpq uit Debian krijgt beveiligingsupdates; psycopg-binary levert oudere bibliotheken mee.
RUN apt-get update && apt-get install --yes --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=from=uv,source=/uv,target=/bin/uv \
    uv sync --locked --no-dev
COPY alembic.ini ./
COPY migrations migrations
COPY app app
# Versie op de statuspagina (ADR-010); de release geeft de tag mee.
ARG APP_VERSIE=ontwikkeling
ENV APP_VERSIE=$APP_VERSIE
# pip is niet nodig (uv installeert); minder code in het image.
RUN pip uninstall --yes --no-cache-dir pip && useradd --system --uid 10001 app
USER 10001
EXPOSE 8000
# --preload: een configuratiefout stopt de container met één regel, in plaats van dat Gunicorn
# de workers blijft herstarten. Geen control socket: de home is read-only en niemand gebruikt hem.
# Het toegangslog gaat via app.toegangslog: zonder querystring en met gemaskeerde codes (ADR-013).
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--preload", "--no-control-socket", \
     "--access-logfile", "-", "--logger-class", "app.toegangslog.Toegangslog", "app:create_app()"]
