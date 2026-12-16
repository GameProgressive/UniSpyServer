# Full-stack SDK capture and offline replay

On test/sdk-headless-replay, run from the UniSpyServer root with the Python project dependencies installed:

```bash
export PYTHONPATH="$PWD/src" UNISPY_CONFIG="$PWD/common/config.json"
python -m unittest -v frontends.tests.gamespy.sdk.sdk_fixes_tests tests.integration.gamespy.sdk.sdk_fixes_tests frontends.tests.gamespy.sdk.sdk_live_tests frontends.tests.gamespy.sdk.sdk_contract_tests frontends.tests.gamespy.server_browser.contract_tests
```

The original 11 live capture tests read 16 entries from sdk_packets.json. Text packets are strings. QR, Server Browser and NAT packets are hex. The server browser fixture is the frontend buffer before transport encryption. Backend results are captured inputs to response builders. Replay uses no sockets, SDK, Redis or SQL queries. All accounts are synthetic. The registration fixture supplies the password hash for login replay. Buddy and Block are additional login responses. NAT reports omit unused padding after the game name.

## Live environment

Use a fresh, isolated database with the schema and sequences from common/UniSpy_pg.sql, no real accounts, and one game row:
`INSERT INTO unispy.games (gameid,gamename,secretkey,description,disabled) VALUES (1,'gmtest','HA6zkS','SDK',false);`
Use a private local copy of common/config.json for UNISPY_CONFIG. Point the backend URL to 127.0.0.1:8080 and PostgreSQL and Redis to loopback. Match database and Redis credentials. Bind every service to 127.0.0.1, changing only WebServices port 80 to 18080. The capture used Python 3.12, PostgreSQL 16, psycopg 3 and Redis. First build the headless SDK on the matching test branch. Use its printed absolute output directory as SDK_BIN. Before starting the frontend, export `UNISPY_AUTH_KEY="$SDK_BIN/auth.pem"`. Keep the private file local. Rebuilds generate a fresh pair. The SDK verifies certificates using the public modulus built into the web probe. Web Auth requires the configured key. There is no embedded fallback. Each certificate gets a separate peer key. This legacy 1024-bit protocol is unsuitable for production.

Start these in separate terminals with the same environment:

```bash
python -m uvicorn backends.routers.home:app --host 127.0.0.1 --port 8080
python -u src/frontends/app.py
```

Wait for POST /health and all ten registrations. Run the UniSpySDK probes documented in Samples/headless/LIVE.md. A fresh account and database are required on every repeat.

## Additional regression coverage

sdk_fixes_tests.py replays synthetic eight-byte GP registration/login, SOAP LoginProfileWithGameId and default socket NAT negotiation. sdk_fix_packets.json stores the SOAP template with placeholders for per-run key material, ciphertext, expiry and signature. Replay uses an ephemeral key, verifies the signature and checks the rejection body. The private network address in INIT packets is replaced with TEST-NET-1. Both NAT roles must report success for each of cookies 667 (default) and 666 (separate game socket).

Wrong-password testing deliberately produces backend HTTP 450 and SDK responseCode 3. An HTTP 500, parse error or timeout fails the probe. GStats still returns a fixed test session key. Loopback success does not measure traversal across real NATs.
