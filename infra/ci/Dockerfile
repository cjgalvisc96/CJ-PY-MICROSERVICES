# Toolbox image for Gitea Actions jobs: the same tools a developer has locally, so the workflow
# can simply call the Taskfile (`task check:quality`, `task release`) - CI and laptop run one script.
FROM python:3.14-slim

ARG UV_VERSION=0.11.19
ARG TASK_VERSION=v3.55.0
ARG KUSTOMIZE_VERSION=v5.8.1

RUN apt-get update \
    && apt-get install -y --no-install-recommends git curl ca-certificates libatomic1 \
    && rm -rf /var/lib/apt/lists/*

# libatomic1: needed by the Node.js runtime pyright downloads.
# docker CLI only: jobs talk to the host daemon through the mounted socket.
COPY --from=docker:29-cli /usr/local/bin/docker /usr/local/bin/docker
# buildx = BuildKit, required by the cache mounts in the service Dockerfile.
COPY --from=docker:29-cli /usr/local/libexec/docker/cli-plugins/docker-buildx /usr/local/libexec/docker/cli-plugins/docker-buildx
COPY --from=ghcr.io/astral-sh/uv:0.11.19 /uv /uvx /usr/local/bin/

RUN curl -fsSL https://taskfile.dev/install.sh | sh -s -- -d -b /usr/local/bin "${TASK_VERSION}" \
    && curl -fsSL "https://github.com/kubernetes-sigs/kustomize/releases/download/kustomize%2F${KUSTOMIZE_VERSION}/kustomize_${KUSTOMIZE_VERSION}_linux_amd64.tar.gz" \
       | tar -xz -C /usr/local/bin kustomize \
    && UV_TOOL_BIN_DIR=/usr/local/bin UV_TOOL_DIR=/opt/uv-tools uv tool install awscli

ENV UV_LINK_MODE=copy
