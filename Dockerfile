ARG PYTHON_VERSION=3.11

FROM python:${PYTHON_VERSION}-bookworm AS base

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV DEBIAN_FRONTEND=noninteractive

RUN mkdir -p /code/src
WORKDIR /code/src

RUN useradd -ms /bin/bash django
RUN chown -R django:django /code

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get -qq update && apt-get -qq install -y \
        gettext \
        postgresql-client \
        tzdata \
        gdal-bin \
        binutils \
        libproj-dev

EXPOSE 8000

FROM base AS build

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update -qq && apt-get install -y -qq \
        git \
        build-essential \
        libpq-dev

USER django

RUN python -m venv /code/venv
ENV PATH="/code/venv/bin:$PATH"

COPY --chown=django:django README.md ./
COPY --chown=django:django pyproject.toml ./
COPY --chown=django:django vectortiles/_version.py vectortiles/
RUN pip install --no-cache-dir .

FROM build AS dev

# Install dev requirements
RUN pip install --no-cache-dir .[dev] -U

CMD ["/code/venv/bin/python", "manage.py", "runserver", "0.0.0.0:8000"]

FROM base AS prod

COPY --chown=django:django --from=build /code/venv /code/venv
ENV PATH="/code/venv/bin:$PATH"

COPY --chown=django:django pyproject.toml pyproject.toml
COPY --chown=django:django manage.py manage.py
COPY --chown=django:django vectortiles /code/src/vectortiles
COPY --chown=django:django test_vectortiles /code/src/test_vectortiles

USER django
RUN pip install --no-cache-dir gunicorn psycopg djangorestframework

CMD ["/code/venv/bin/gunicorn", "-b", "0.0.0.0:8000", "test_vectortiles.wsgi:application", "--workers", "1"]
