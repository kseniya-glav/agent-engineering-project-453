FROM python:3.14-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl git make ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL https://deb.nodesource.com/setup_26.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && npm install -g pnpm@12.11.2 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --all-extras --no-dev

COPY . .

RUN uv sync --frozen --all-extras

RUN make -n start >/dev/null && uv run python -c "import incident_agent.http" && node --version && pnpm --version

EXPOSE 8080

HEALTHCHECK --interval=5s --timeout=3s --start-period=15s --retries=12 CMD curl -f http://localhost:${PORT:-8080}/health || exit 1

CMD ["make", "start"]
