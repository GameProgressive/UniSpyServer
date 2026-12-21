FROM python:3.12-slim AS runtime
WORKDIR /unispy-server
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt requirements-relay.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-relay.txt
ENV PYTHONPATH=/unispy-server/src \
    PYTHONUNBUFFERED=1
WORKDIR /unispy-server/src
COPY src/core/ core/

FROM runtime AS backend
COPY src/backends/ backends/
# Only the frontend protocol functions needed for credential-bound checks.
COPY src/frontends/library/passwords.py frontends/library/
COPY src/frontends/verification/ frontends/verification/
COPY common/migrations/ /unispy-server/common/migrations/
CMD ["python", "-m", "backends.server"]

FROM runtime AS frontend
COPY src/frontends/ frontends/
CMD ["python", "-m", "frontends.app"]

# Preserve the default combined image for source-based Compose builds.
FROM backend AS combined
COPY src/frontends/ frontends/
