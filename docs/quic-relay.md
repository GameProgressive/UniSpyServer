# Plan B — optional QUIC relay for NATNEG

This implements the relay-only path of #56. The normal frontend and API still
run on the server. Run one extra local adapter per player. No change is needed
to the game's NATNEG wire format. Configure its NATNEG hosts to resolve to the
local adapter. Other GameSpy services, including availability checks, still
require their usual endpoints. Local DNS or launcher configuration is external.

- Game ↔ local adapter: IPv4 loopback UDP 27901 for negotiation and a dynamically
  allocated loopback port per session for gameplay.
- Adapter ↔ relay: one certificate-verified QUIC connection per player, UDP
  4433 by default, ALPN `unispy-relay/1`. Both NATNEG and game packets use
  DATAGRAM. No HTTP POST per game packet, WSS fallback or direct peer fallback.
- Relay ↔ server-side NATNEG: UDP to 127.0.0.1:27901 on the relay host.
  Keep this listener private. The existing service calls the FastAPI backend.
  Only paired gameplay crosses directly between QUIC connections. Both TLS
  connections terminate at the relay. This is hop-by-hop encryption.
- Each player needs a distinct random 32-byte transport key. Send it privately
  to that player only. Never distribute the server private key. These keys are
  independent of GameSpy credentials. Use a dedicated relay and allowlist for
  a trusted group. The first authorized client to claim a cookie/role owns it
  until expiry. This version has no matchmaking-issued session authorization.
  Do not share a relay across untrusted groups or reuse active cookies.

## Local smoke test (Linux, Python 3.12)

Install the normal UniSpyServer environment and set up a fresh test database,
Redis, backend and frontend per [SDK_LIVE.md](../src/frontends/tests/SDK_LIVE.md).
Build the matching UniSpySDK test branch and set SDK_BIN to its output directory.
Use the SDK build's auth.pem for the existing Web Auth test only.

From the UniSpyServer root in a separate shell:

```bash
export PYTHONPATH="$PWD/src"
python -m pip install -r requirements-relay.txt
python -m unittest frontends.tests.quic_relay_tests
umask 077
d=$(mktemp -d)
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=localhost \
  -addext subjectAltName=IP:127.0.0.1 -keyout "$d/key" -out "$d/cert"
openssl rand -hex 32 > "$d/a"
openssl rand -hex 32 > "$d/b"

python -m backends.relay.server --cert "$d/cert" --key "$d/key" \
  --clients "$d/a" "$d/b" &
relay=$!
sleep 1
python -m frontends.relay.client --server 127.0.0.1 --ca "$d/cert" \
  --client-key "$d/a" --bind 127.0.0.2 &
first=$!
python -m frontends.relay.client --server 127.0.0.1 --ca "$d/cert" \
  --client-key "$d/b" --bind 127.0.0.3 &
second=$!
```

After both adapters log "QUIC relay ready", run from the UniSpySDK root in
that shell:

```bash
UNISPY_RELAY_PAIR=1 bash Samples/headless/run-live.sh "$SDK_BIN"
kill "$first" "$second" "$relay"
```

The pair probe checks the returned loopback address and port and exchanges
64-byte and 1400-byte payloads in both directions for cookies 667 and 666.
To test restart on a fresh stack, launch both pair binaries with
`UNISPY_RELAY_PAIR=1 UNISPY_RELAY_RESTART=1` and arguments `gmtest 0` and
`gmtest 1` respectively, outside the suite's 20-second timeout. After both
print their first counts, restart only the relay using the same keys. Both
repeat the exchange after 22 seconds. Missing datagrams are never retransmitted.

For separate hosts bind the server to its reachable address, use a certificate
matching the relay hostname and point each adapter's --server to it. Use
--ca for a private CA. The default client bind is 127.0.0.1 on each machine.
The SDK probe's .2/.3 addresses are specific to the single-host test.

## Limits

The six-byte header carries kind, cookie and role. Game payloads over 1100
bytes use 1024-byte fragments with sequence, index and count. Reassembly is
bounded to 16 partial messages per role and a 500 ms window. A lost fragment
drops its packet. Sessions expire after 120 idle seconds. The relay supports
4096 legs, adapters 128 local roles. aioquic is pinned because the congestion
guard checks its internal pending datagram queue. Revalidate on upgrade.

This implementation covers INIT, CONNECT, CONNECT_ACK, ERT_ACK, PING and
REPORT for the tested SDK path. NAT discovery and arbitrary non-NATNEG game
traffic sent outside the negotiated socket are outside this tunnel. Use one
relay process per pairing domain. Real WAN loss, capacity and independent
host compatibility require separate validation.
