FROM python:3.13-slim AS base

WORKDIR /src

COPY pyproject.toml .
RUN pip install poetry

FROM base AS dependencies
RUN poetry install --only main

FROM base AS development
RUN poetry install
COPY . .

FROM dependencies AS production
COPY citycom_mv_api src
# COPY settings.conf src
# COPY logging.conf src
