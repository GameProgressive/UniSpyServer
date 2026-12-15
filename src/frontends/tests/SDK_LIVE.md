# Full-stack SDK capture and offline replay

On test/sdk-headless-replay, run from the UniSpyServer root with the Python project dependencies installed:

```bash
export PYTHONPATH="$PWD/src" UNISPY_CONFIG="$PWD/common/config.json"
python -m unittest -v frontends.tests.sdk_live_tests frontends.tests.sdk_contract_tests frontends.tests.gamespy.server_browser.contract_tests
```

The new 11 tests read 16 entries from sdk_packets.json. Text packets are strings. QR, Server Browser and NAT packets are hex. The server browser fixture is the frontend buffer before transport encryption. Backend results are captured inputs to response builders. Replay uses no sockets, SDK, Redis or SQL queries. All accounts are synthetic. The registration fixture supplies the password hash for login replay. Buddy and Block are additional login responses. NAT reports omit unused padding after the game name.

## Live environment

Use a fresh, isolated database with the schema and sequences from common/UniSpy_pg.sql, no real accounts, and one game row:
`INSERT INTO unispy.games (gameid,gamename,secretkey,description,disabled) VALUES (1,'gmtest','HA6zkS','SDK',false);`
Use a private local copy of common/config.json for UNISPY_CONFIG. Point the backend URL to 127.0.0.1:8080 and PostgreSQL and Redis to loopback. Match database and Redis credentials. Bind every service to 127.0.0.1, changing only WebServices port 80 to 18080. The capture used Python 3.12, PostgreSQL 16, psycopg 3 and Redis. Start these in separate terminals with the same environment:

```bash
python -m uvicorn backends.routers.home:app --host 127.0.0.1 --port 8080
python -u src/frontends/app.py
```

Wait for /health and all ten registrations. Run the UniSpySDK probes documented in Samples/headless/LIVE.md. A fresh account and database are required on every repeat.

## Observations

GP registration and login, empty buddy/block lists, absent email, Chat welcome/PONG, Peer connection, GStats session, QR heartbeat, one-server SBv2 list and empty SAKE query passed. GStats currently returns a fixed session key. The NAT pair succeeded with separate game sockets and loopback discovery. The default socket variant reached CONNECT but timed out waiting for peer pings. Its report also failed to correlate to an INIT record. The eight-character synthetic password test hit a UnicodeDecodeError in password_encoder.decode. The successful registration used six characters.

AuthService LoginProfile failed with HTTP 500 at the backend cdkey assertion. The SDK writer omits cdkey. No success fixture was created for that call. Do not bypass authentication to force this test to pass.
