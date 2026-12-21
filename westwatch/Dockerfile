# syntax=docker/dockerfile:1
# Westwatch: weekly UK AI/ML job-market snapshot, built on the open-source `odyssean` toolkit.
# Build context is the REPOSITORY ROOT (Railway default): docker build -f westwatch/Dockerfile ...
# Base install plus the `postgres` extra only: no torch, ml, cv or LLM extras.

FROM python:3.12-slim-bookworm AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /usr/local/bin/uv
# A pip/uv requirement spec. The default tracks the toolkit's core branch; override it with the
# ODYSSEAN_SPEC Railway variable and pin to a TAG or COMMIT once a release is cut, for example:
#   odyssean[postgres] @ git+https://github.com/Viraj97-SL/odyssean.git@v0.1.0
ARG ODYSSEAN_SPEC="odyssean[postgres] @ git+https://github.com/Viraj97-SL/odyssean.git@14c553be73fc25b1fc428ea163fd518c6b81f054"
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
RUN test -n "${ODYSSEAN_SPEC}" || { \
      echo "ERROR: ODYSSEAN_SPEC is empty. Unset the Railway variable ODYSSEAN_SPEC to use the default, or set it to: odyssean[postgres] @ git+https://github.com/Viraj97-SL/odyssean.git@<tag-or-commit>" >&2; \
      exit 1; }
# git is needed only to resolve a git+https spec; it stays in the build stage (unpinned apt is fine there).
# hadolint ignore=DL3008
RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
RUN uv venv /app/.venv \
    && uv pip install --python /app/.venv/bin/python --no-cache "${ODYSSEAN_SPEC}"

FROM python:3.12-slim-bookworm AS runtime
ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    ODYSSEAN_DATA_DIR=/data \
    MPLCONFIGDIR=/tmp/matplotlib
RUN groupadd --system --gid 10001 westwatch \
    && useradd --system --uid 10001 --gid westwatch --no-create-home --shell /usr/sbin/nologin westwatch \
    && mkdir /data /usr/local/lib/westwatch \
    && chown westwatch:westwatch /data
COPY --from=build --chown=westwatch:westwatch /app/.venv /app/.venv
COPY --chmod=0755 westwatch/weekly.sh /usr/local/bin/westwatch-weekly
# The directory is made above with the default 0755. Left to COPY, it is created with this
# --chmod (0644, no search bit) and the non-root user cannot open the file inside it.
COPY --chmod=0644 westwatch/sent_guard.py /usr/local/lib/westwatch/sent_guard.py
USER 10001:10001
WORKDIR /data
# A run-to-completion job: the exit code is the health signal.
HEALTHCHECK NONE
ENTRYPOINT ["westwatch-weekly"]
