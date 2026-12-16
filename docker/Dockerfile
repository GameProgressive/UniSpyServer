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
COPY common/migrations/ /unispy-server/common/migrations/
CMD ["uvicorn", "--host", "0.0.0.0", "--port", "8080", "backends.routers.home:app"]

FROM runtime AS frontend
COPY src/frontends/ frontends/
CMD ["python", "-m", "frontends.app"]

# Preserve the default combined image for source-based Compose builds.
FROM backend AS combined
COPY src/frontends/ frontends/
