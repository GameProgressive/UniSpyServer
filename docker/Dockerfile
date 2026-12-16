FROM python:3.12-slim
WORKDIR /unispy-server
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt requirements-relay.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-relay.txt
COPY src/ src/
ENV PYTHONPATH=/unispy-server/src \
    PYTHONUNBUFFERED=1 \
    UNISPY_CONFIG=/unispy-server/common/config.json
WORKDIR /unispy-server/src
