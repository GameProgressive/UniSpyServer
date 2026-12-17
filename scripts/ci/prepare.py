"""Bootstrap disposable loopback-only CI services, never load production rows."""

import json
import os
import secrets
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backends.library.database.gamespy import Games
from backends.library.database.partner_auth import Partner, PartnerRule

work = Path(os.environ["CI_WORK"])
mode = os.environ["MODE"]
if mode == "restart":
    mode = "relay"
if os.environ["PGDATABASE"] != "unispy_ci" or os.environ["PGHOST"] != "127.0.0.1":
    raise SystemExit("Local unispy_ci database required")
subprocess.run(
    [sys.executable, "scripts/database/migrate.py", "upgrade", "--libpq"], check=True
)
with Session(create_engine("postgresql+psycopg://")) as db, db.begin():
    db.add(
        Games(
            game_id=1,
            game_name="gmtest",
            secret_key="HA6zkS",
            description="SDK",
            disabled=False,
        )
    )
    if mode == "direct":
        db.add(Partner(issuer="nas"))
        db.flush()
        db.add(
            PartnerRule(
                issuer="nas", partner_id=11, namespace_id=16, game_names=["gmtest"]
            )
        )
if mode in ("unit", "direct"):
    (work / "server.json").write_text('{"mode":"direct"}')
else:
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-days",
            "1",
            "-subj",
            "/CN=localhost",
            "-addext",
            "subjectAltName=IP:127.0.0.1",
            "-keyout",
            "key",
            "-out",
            "cert",
        ],
        cwd=work,
        check=True,
        stderr=subprocess.DEVNULL,
    )
    keys = []
    for index in (2, 3):
        file = work / f"k{index}"
        file.write_text(secrets.token_hex(32))
        keys.append(str(file))
        client_mode = ("auto" if index == 2 else "relay") if mode == "mixed" else mode
        (work / f"c{index}.json").write_text(
            json.dumps(
                {
                    "mode": client_mode,
                    "bind": f"127.0.0.{index}",
                    "server": "127.0.0.1",
                    "ca": str(work / "cert"),
                    "client_key": str(file),
                }
            )
        )
    (work / "server.json").write_text(
        json.dumps(
            {
                "mode": "auto" if mode == "mixed" else mode,
                "cert": str(work / "cert"),
                "key": str(work / "key"),
                "clients": keys,
            }
        )
    )

# Generate separate JSON fixtures, including a combined view for integration tests.
import base64
from copy import deepcopy

configs = {
    p.stem: json.loads(p.read_text()) for p in Path("common/config").glob("*.json")
}
c = configs["backend"] = json.loads(Path("common/backend.example.json").read_text())
configs.update(
    {
        "private/" + p.stem: json.loads(p.read_text())
        for p in Path("common/private.example").glob("*.json")
    }
)
c["postgresql"].update(
    server="127.0.0.1",
    port=5432,
    username="unispy",
    database="unispy_ci",
    password=os.environ["PGPASSWORD"],
    ssl_mode="disable",
)
configs["frontend"]["backend"]["url"] = "127.0.0.1:8080"
configs["logging"]["logging"]["path"] = str(work / "logs") + "/"
servers = configs["gamespy"]["servers"]
for service in servers.values():
    service["listening_address"] = "127.0.0.1"
servers["WebServices"]["listening_port"] = 18080
overrides = {"NATNEG_MODE": os.environ["MODE"]}
if mode == "unit":
    overrides = {"TEST_POSTGRES": "1"}
else:
    overrides["AUTH_KEY"] = sys.argv[1] + "/auth.pem"
overrides["RELAY_SIGNING_KEY"] = secrets.token_hex(32)
if mode == "direct":
    overrides.update(
        {
            k: v.format(work=work)
            for k, v in {
                "DWC_SERVICES": "all",
                "DWC_BIND_IP": "127.0.0.1",
                "NAS_DLS1_HOST": "127.0.0.1:8091",
                "NAS_REQUIRE_PASSWORD": "1",
                "DWC_GAMESTATS2_TITLES": "testdwc:AAAAAAAAAAAAAAAAAAAA0001966100001a2b00fffffb89abcdef",
                "DWC_GAMESTATS2_ADMIN_ALLOWED_IPS": "192.0.2.8",
                "GATEWAY_BIND_IP": "127.0.0.1",
                "EA_SERVICES": "all",
                "SCE_SERVICES": "all",
                "PUBLISHERS_SERVICES": "all",
                "URS_ENABLED": "1",
                "URS_BIND_IP": "127.0.0.1",
                "BLAZE_REDIRECTOR_SERVER_INSTANCE_HOST": "127.0.0.1",
                "BLAZE_REDIRECTOR_SERVER_INSTANCE_PORT": "42127",
                "BLAZE_REDIRECTOR_SERVER_INSTANCE_SECURE": "1",
                "SSL_EDGE_ENABLED": "1",
                "SSL_EDGE_BIND_ADDR": "127.0.0.1:18443",
                "SSL_EDGE_UPSTREAM_ADDR": "127.0.0.1:18080",
                "SSL_EDGE_MODERN_CERT_FILE": "{work}/edge.pem",
                "SSL_EDGE_MODERN_KEY_FILE": "{work}/edge.key",
                "FESL_TLS": "on",
                "NP_TLS_CERT": "{work}/edge.pem",
                "NP_TLS_KEY": "{work}/edge.key",
            }.items()
        }
    )
    for name in [
        "URS_API_TOKEN",
        "MUIS_HTTP_TOKEN",
        "DLS1_INTERNAL_TOKEN",
        "WAPP_INTERNAL_TOKEN",
        "WIICONNECT24_HASH_KEY",
        "PKMN_GTS_GEN4_KEY",
        "PKMN_GTS_GEN5_KEY",
        "PKMN_PLAZA_KEY",
    ]:
        overrides[name] = secrets.token_hex(24)
    overrides["PKMN_GAMESYNC_BASIC_AUTH_HEADER"] = (
        "Basic " + base64.b64encode(secrets.token_bytes(24)).decode()
    )
    for service in ("FESL", "BLAZE_REDIRECTOR"):
        overrides[service + "_TLS_CERT_FILE"] = str(work / "edge.pem")
        overrides[service + "_TLS_KEY_FILE"] = str(work / "edge.key")


def write_role(name, exclude="", **extra):
    directory = work / name
    directory.mkdir()
    (directory / "private").mkdir()
    remaining = {**overrides, **extra}
    for module, data in deepcopy(configs).items():
        for section, fields in data.get("options", {}).items():
            for key in fields:
                option = f"{section}_{key}".upper()
                if option in remaining:
                    fields[key] = remaining.pop(option)
        if (
            exclude == "backend"
            and module.startswith("private/")
            and module
            not in (
                "private/gamespy_pcm",
                "private/relay",
                "private/ea",
                "private/ea_matchbot",
            )
        ):
            continue
        if exclude == "frontend" and module in ("private/ea", "private/ea_matchbot"):
            continue
        if module != exclude:
            (directory / (module + ".json")).write_text(json.dumps(data))
    if remaining:
        raise ValueError(list(remaining))


write_role("config")
write_role("frontend-config", "backend")
write_role("backend-config", "frontend")
if mode not in ("unit", "direct"):
    write_role("relay-config", "backend", RELAY_CONFIG=str(work / "server.json"))
    for i in (2, 3):
        write_role(
            f"player{i}-config",
            "backend",
            RELAY_CONFIG=str(work / f"c{i}.json"),
        )
