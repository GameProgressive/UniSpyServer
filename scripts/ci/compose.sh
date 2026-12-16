#!/usr/bin/env bash
set -euo pipefail
cd docker/compose
for file in *.yml frontends/*.yml; do
    docker compose -f "$file" --profile '*' config --quiet
done
docker compose --profile '*' config --format json | python -c '
import json, pathlib, sys
services = json.load(sys.stdin)["services"]
for name, service in services.items():
    for volume in service.get("volumes", []):
        if volume["target"] == "/unispy-server/common/config.json":
            assert pathlib.Path(volume["source"]).samefile("../../common/config.json"), name
'
trap 'docker compose --profile "*" logs --tail 40; docker compose --profile "*" down' EXIT
docker compose -f env.yml up -d --wait --wait-timeout 150
docker compose -f backend.yml up -d --build --wait --wait-timeout 120
docker compose up -d --wait --wait-timeout 120 gamespy-psp
curl --retry 10 --retry-connrefused --retry-delay 1 --fail --silent --show-error \
    -H 'Content-Type: application/json' \
    -d '{"info":{"server_id":"00000000-0000-4000-8000-000000000001","client_ip":"127.0.0.1","client_port":8080},"data":{}}' \
    http://127.0.0.1:8080/health/ready
for attempt in {1..20}; do
    if (echo >/dev/tcp/127.0.0.1/29901) 2>/dev/null; then exit 0; fi
    sleep 1
done
exit 1
