FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
COPY --from=ghcr.io/astral-sh/uv:0.9.13@sha256:f07d1bf7b1fb4b983eed2b31320e25a2a76625bdf83d5ff0208fe105d4d8d2f5 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY src ./src
RUN uv sync --frozen --no-dev && useradd --uid 10001 --create-home somafold && mkdir /data && chown somafold:somafold /data
ENV PATH="/app/.venv/bin:$PATH" SOMAFOLD_DB=/data/health.db
USER somafold
EXPOSE 8765
CMD ["somafold", "serve", "--host", "0.0.0.0"]
