# Full-stack SDK capture and offline replay

Run from the UniSpyServer root with the Python project dependencies installed:

```bash
export PYTHONPATH="$PWD/src"
python -m unittest -v frontends.tests.gamespy.sdk.sdk_fixes_tests tests.integration.gamespy.sdk.sdk_fixes_tests frontends.tests.gamespy.sdk.sdk_live_tests frontends.tests.gamespy.sdk.sdk_contract_tests frontends.tests.gamespy.server_browser.contract_tests
```

The original 11 live capture tests read 16 entries from sdk_packets.json. Text packets are strings. QR, Server Browser and NAT packets are hex. The server browser fixture is the frontend buffer before transport encryption. Backend results are captured inputs to response builders. Replay uses no sockets, SDK or SQL queries. All accounts are synthetic. The registration fixture supplies the password hash for login replay. Buddy and Block are additional login responses. NAT reports omit unused padding after the game name.

## Live environment

Use the UniSpySDK commit pinned in [UniSpy CI](../../../../../.github/workflows/ci.yml). Follow [CI setup](../../../../../docs/ci-cd.md) and [the fixture builder](../../../../../scripts/ci/prepare.py) for disposable PostgreSQL, schema initialization and test accounts. Never use a production database.

The SDK build generates a temporary auth.pem and compiles the matching public modulus into the web probe. Keep the private key in the isolated test environment. Direct mode uses HTTP port 18080 and verifies HTTPS separately on 18443. See [the live test script](../../../../../scripts/ci/test.sh) for startup, registration checks, execution and cleanup.

## Additional regression coverage

sdk_fixes_tests.py replays synthetic eight-byte GP registration/login, SOAP LoginProfileWithGameId and default socket NAT negotiation. sdk_fix_packets.json stores the SOAP template with placeholders for per-run key material, ciphertext, expiry and signature. Replay uses an ephemeral key, verifies the signature and checks the rejection body. The private network address in INIT packets is replaced with TEST-NET-1. Both NAT roles must report success for each of cookies 667 (default) and 666 (separate game socket).

Wrong-password testing deliberately produces backend HTTP 450 and SDK responseCode 3. An HTTP 500, parse error or timeout fails the probe. GStats still returns a fixed test session key. Loopback success does not measure traversal across real NATs.
