FROM ghcr.io/astral-sh/uv:latest AS tools
FROM python:3.12-slim AS runtime
COPY --from=tools /uv /usr/local/bin/uv
COPY --from=ghcr.io/jqlang/jq:latest /jq /usr/local/bin/jq
