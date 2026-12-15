"""Bootstrap disposable loopback-only CI services, never load production rows."""

import json
import os
import re
import secrets
import subprocess
from pathlib import Path

work = Path(os.environ["CI_WORK"])
mode = os.environ["MODE"]
if mode == "restart":
    mode = "relay"
if os.environ["PGDATABASE"] != "unispy_ci" or os.environ["PGHOST"] != "127.0.0.1":
    raise SystemExit("Local unispy_ci database required")
sql = Path("common/UniSpy_pg.sql").read_text(encoding="utf-8")
sql = re.sub(r"^COPY [^\n]*\n.*?^\\\.$", "", sql, flags=re.MULTILINE | re.DOTALL)
if re.search(r"^(COPY|INSERT|TRUNCATE|DROP)\b", sql, re.MULTILINE | re.IGNORECASE):
    raise SystemExit("Unexpected data or destructive SQL in schema")
sql += "\n" + Path("common/migrations/protocol_schemas.sql").read_text(encoding="utf-8")
sql += """
INSERT INTO gamespy.games(game_id,game_name,secret_key,description,disabled)
VALUES (1,'gmtest','HA6zkS','SDK',false);
"""
subprocess.run(
    ["psql", "-X", "-v", "ON_ERROR_STOP=1", "-q"],
    input=sql,
    text=True,
    check=True,
    stdout=subprocess.DEVNULL,
)
for migration in ("dwc", "ea", "sce", "publishers"):
    subprocess.run(
        [
            "psql",
            "-Xq",
            "-v",
            "ON_ERROR_STOP=1",
            "-f",
            f"common/migrations/{migration}.sql",
        ],
        check=True,
    )
c = json.loads(Path("common/config.json").read_text())
c.pop("mongodb", None)
c["backend"].update(
    url="127.0.0.1:8080",
    token_secret_key=secrets.token_hex(32),
    is_check_public_ip=False,
)
c["postgresql"].update(
    server="127.0.0.1",
    port=5432,
    username="unispy",
    database="unispy_ci",
    password=os.environ["PGPASSWORD"],
    ssl_mode="disable",
)
c["redis"].update(server="127.0.0.1", port=6379, user="", password="", ssl=False)
c["logging"]["path"] = str(work / "logs") + "/"
for service in c["servers"].values():
    service["listening_address"] = "127.0.0.1"
c["servers"]["WebServices"]["listening_port"] = 18080
(work / "config.json").write_text(json.dumps(c))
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
