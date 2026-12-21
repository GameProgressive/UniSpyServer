#!/usr/bin/env bash
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true ]] || { echo "Requires an isolated Actions runner"; exit 1; }
python3 docker/configure_tests.py
python3 docker/configure.py
cd docker/compose
diff -u <(printf '%s\n' backends migrate postgresql) <(docker compose config --services | sort)
for file in *.yml frontends/*.yml; do
    docker compose -f "$file" --profile '*' config --quiet
done
docker compose --profile '*' config --format json | python -c '
import json, pathlib, re, sys
services = json.load(sys.stdin)["services"]
assert services["backends"]["depends_on"]["migrate"]["condition"] == "service_completed_successfully"
assert services["migrate"]["depends_on"]["postgresql"]["condition"] == "service_healthy"
for name, service in services.items():
    command = service.get("command", [])
    if isinstance(command, str):
        command = command.split()
    if name not in {"backends", "migrate", "postgresql"}:
        assert command[:3] == ["python", "-u", "-m"], (name, command)
        module = command[3]
        assert module.startswith("frontends."), name
        if name in {"relay-player", "unispy_quic_player"}:
            assert module.endswith(".player_launcher"), module
        elif name != "matchbot":
            assert module.endswith(".server_launcher"), (name, module)
        path = pathlib.Path("../../src", *module.split("."))
        assert path.with_suffix(".py").is_file() or (path / "__main__.py").is_file(), name
    for volume in service.get("volumes", []):
        if volume["target"].startswith("/unispy-server/common/config/"):
            source = pathlib.Path(volume["source"]).resolve()
            assert source.is_file() and source.is_relative_to(pathlib.Path("../../common/config").resolve()), name
            if name not in ("backends", "migrate"):
                assert source.name != "backend.json", name
        if volume["target"].startswith("/unispy-server/common/credentials/"):
            source = pathlib.Path(volume["source"]).resolve()
            relative = source.relative_to(pathlib.Path("../../common/credentials").resolve()).as_posix()
            allowed = {
                "electronic-arts-crysis-2": {"ea"},
                "matchbot": {"ea_matchbot"},
                "gamespy-pcm": {"gamespy_pcm","player"},
                "gamespy-web": {"player"},
                "gamespy-cdkey": {"player"},
                "gamespy-gs": {"player"},
                "bioware": {"player"},
                "unispy_relay_server": {"relay"},
                "backends": {"common", "gamespy", "gamespy_pcm", "relay", "dwc", "sce", "bioware"},
            }
            assert source.is_dir() and relative in allowed.get(name, set()), name
    if name != "postgresql":
        assert not any(k.startswith("UNISPY_") for k in (service.get("environment") or {})), name
'
trap 'docker compose --profile "*" logs --tail 40; docker compose --profile "*" down' EXIT
docker compose -f env.yml up -d --wait --wait-timeout 150
docker compose -f backend.yml up -d --build --wait --wait-timeout 120
docker compose exec -T backends python -m backends.library.database.migrate check
docker compose up -d --wait --wait-timeout 120 gamespy-psp electronic-arts-theater
curl --retry 10 --retry-connrefused --retry-delay 1 --fail --silent --show-error \
    -H 'Content-Type: application/json' \
    -d '{"info":{"server_id":"00000000-0000-4000-8000-000000000001","client_ip":"127.0.0.1","client_port":8080},"data":{}}' \
    http://127.0.0.1:8080/health/ready
for port in 29901 18275 18056; do
    for attempt in {1..30}; do
        if (echo >/dev/tcp/127.0.0.1/"$port") 2>/dev/null; then break; fi
        if [[ $attempt == 30 ]]; then echo "Listener unavailable on $port"; exit 1; fi
        sleep 1
    done
done
