# syntax=docker/dockerfile:1
# One Dockerfile, one image per deployable: `--build-arg SERVICE=orders` installs only that
# workspace member and its dependencies, so services ship (and roll back) independently.

FROM docker.io/library/python:3.14-slim AS base
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    PATH="/opt/venv/bin:$PATH"
WORKDIR /app

FROM base AS builder
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /usr/local/bin/
ARG SERVICE
ARG COMMAND=${SERVICE}-service
COPY pyproject.toml uv.lock ./
COPY libs libs
COPY services services
COPY tools tools
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-default-groups --no-editable --package "${SERVICE}" \
    && ln -s "/opt/venv/bin/${COMMAND}" /opt/venv/bin/entrypoint

FROM base AS prod
ARG SERVICE
ARG VERSION=dev
# Security fixes released since the base image was built; pip is not needed at run time.
RUN apt-get update && apt-get upgrade --yes && rm -rf /var/lib/apt/lists/* \
    && pip uninstall --yes --root-user-action=ignore pip \
    && useradd --uid 10001 --no-create-home appuser
COPY --from=builder /opt/venv /opt/venv
USER 10001
ENV SERVICE_NAME=${SERVICE} SERVICE_VERSION=${VERSION}
EXPOSE 50051
CMD ["entrypoint"]
