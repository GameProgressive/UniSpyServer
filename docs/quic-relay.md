# GameSpy QUIC relay for NATNEG

For protocol-neutral rooms see [shared QUIC v2](shared-quic.md). Shared connection handling, reconnect logic and peer path support live in `frontends.relay.quic`.

The shared QUIC transport in `frontends.library.network.quic` negotiates
the caller's ALPN and bounds queued datagrams and fragment reassembly.
`frontends.library.network.relay` owns endpoint lifetimes, connected UDP
forwarding and delivery between ready sessions. Neither layer parses NATNEG.

`core.contracts.gamespy.quic_relay` defines the v1 wire layout and settings.
`frontends.gamespy.protocols.quic_relay` owns parsing, player pairing, QR2,
peer path negotiation and the server and player launchers. Existing JSON
settings, ports and relay-only v1 framing are unchanged. Automatic path negotiation requires upgraded adapters and a relay supporting Q1. Update custom
Python launch commands to the module paths below.

This implements local QUIC adapters for #56. The normal frontend and API still
run on the server. Run one extra local adapter per player. No change is needed
to the game's NATNEG wire format. Configure its NATNEG hosts to resolve to the
local adapter. The integrated launcher also tunnels the QR2 availability check on UDP 27900.
Other GameSpy services still require their usual endpoints. Local DNS or launcher configuration is external.

- Game ↔ local adapter: IPv4 loopback UDP 27901 for negotiation and a dynamically
  allocated loopback port per session for gameplay.
- Adapter ↔ relay: one certificate-verified QUIC connection per player, UDP
  4433 by default, ALPN `unispy-relay/1`. NATNEG and relayed game packets use
  DATAGRAM. There is no plaintext fallback or WSS fallback.
- Relay ↔ server-side NATNEG: UDP to 127.0.0.1:27901 on the relay host.
  Keep this listener private. The existing service calls the FastAPI backend.
  Relayed gameplay uses hop-by-hop encryption. Authorized direct gameplay uses a separate end-to-end QUIC connection.
- Each player needs a distinct random 32-byte transport key. Send it privately
  to that player only. The shared TLS key is public and does not identify a player. These keys are
  independent of GameSpy credentials. Use a dedicated relay and allowlist for
  a trusted group. The first authorized client to claim a cookie/role owns it
  until expiry. This version has no matchmaking-issued session authorization.
  Do not share a relay across untrusted groups or reuse active cookies.

## Integrated launchers

Install requirements-relay.txt alongside the usual dependencies. Set
`CONFIG.common.relay.config` **per process** to a JSON file. Use absolute paths for
player key files. Leaving the variable unset preserves legacy behavior.
An unreadable or invalid file fails startup.

| Mode | Relay frontend | Player |
| --- | --- | --- |
| direct | Leave the relay stopped. Set CONFIG.gamespy.nat_negotiation.mode=direct on the API to skip relay selection. | Original full frontend, no local tunnel. |
| relay | QUIC relay only | Local adapter, no peer disclosure or direct probes |
| auto | Permit encrypted IPv4 peer paths | Local adapter, opt in to peer probes |

The relay defaults to QUICRelay in relay.json and NatNegotiation and QueryReport in gamespy.json. Explicit CLI or role file settings override the corresponding defaults.

Relay frontend example (server.json):

```json
{
  "mode": "relay", "bind": "0.0.0.0", "port": 4433,
  "clients": ["/etc/unispy/a.key", "/etc/unispy/b.key"],
  "nat_port": 27901, "qr_port": 27900
}
```

Player example (player.json):

```json
{
  "mode": "relay", "server": "relay.example.com", "port": 4433,
  "client_key": "/etc/unispy/a.key",
  "bind": "127.0.0.1", "nat_port": 27901, "qr_port": 27900
}
```

Run from the repository root with PYTHONPATH set to src. Start the API and GameSpy frontend with
common/config/backend.json. The separate QUIC frontend owns player tunnels.
It contacts the NATNEG and QR frontends on loopback by default. Use
CONFIG.common.relay.nat_host and CONFIG.common.relay.qr_host for separate frontend hosts.
Keep the client allowlist on the relay. Both endpoints use the fixed frontend TLS identity. Old cert, key and ca settings are ignored.

```bash
python -m uvicorn backends.routers.home:app --port 8080
# Set CONFIG.common.relay.config to null
python -m frontends.app
# CONFIG.common.relay.config = server.json
python -m frontends.gamespy.protocols.quic_relay.applications.server_launcher
```

Run on each player machine with its own transport key. The adapter needs
no PostgreSQL or GameSpy auth configuration.

```bash
# CONFIG.common.relay.config = player.json
python -m frontends.gamespy.protocols.quic_relay.applications.player_launcher
```

For the two-adapter loopback SDK test below, set player bind addresses to
127.0.0.2 and 127.0.0.3, use the test CA and server 127.0.0.1. With integrated
launchers use both UNISPY_RELAY_PAIR=1 and UNISPY_RELAY_QR=1 when running the
SDK suite. For standalone adapters, pass --qr-port 27900 to enable QR checks.

### Automatic routing

Set both player configurations and the relay to `auto`. Set
`CONFIG.gamespy.nat_negotiation.mode=auto` on the API. Only the backend holds `common/credentials/common/relay.signing_key`. Restrict access to the API to trusted frontends. The listener uses the existing
private POST channel at `CONFIG.common.relay.api_url` (default
`http://127.0.0.1:8080`, Compose `http://backends:8080`). Use HTTPS across
untrusted networks. Missing authorization leaves gameplay on the relay.
The default installation still starts in direct mode without local adapters.

After NATNEG completes, the relay sends both verified IPv4 observations,
connection generations, consent, hashed player identities and the accepting
adapter's certificate digest to `/Relay/AuthorizePath` (legacy alias `/GameSpy/Relay/AuthorizePath`). The API trusts
the private relay listener to verify endpoint ownership. Both players must
opt in. Enabling auto discloses their observed addresses to each other.
The relay distributes grants over the authenticated player tunnels.

The adapters reuse the UDP sockets that established those tunnels. Role 1
opens the reverse NAT mapping and accepts QUIC. Role 0 checks the shared
certificate and hostname. Both sides prove possession of the session grant
inside QUIC and carry game data in DATAGRAM frames with ALPN
`unispy-peer/1`. The old AES-GCM UDP format is no longer accepted.
The relay tunnel stays connected for NATNEG, QR2, renewals and fallback.

A missing probe response for three seconds or an authorization lease older
than 25 seconds sends subsequent packets through the existing relay. Lost
datagrams are not replayed. Probes continue while authorized, allowing
recovery. IPv6, mixed modes and failed hole punching stay relayed.
Look for `QUIC peer gameplay received` on each player to confirm direct data.
This optimization only applies to GameSpy player adapters. It does not
redirect ordinary game clients or DME sessions.

## Local smoke test (Linux, Python 3.12)

Install the normal UniSpyServer environment and set up a fresh test database,
backend and frontend per [SDK_LIVE.md](../src/tests/integration/gamespy/sdk/SDK_LIVE.md).
Build the matching UniSpySDK test branch and set SDK_BIN to its output directory.
Use the SDK build's auth.pem for the existing Web Auth test only.

From the UniSpyServer root in a separate shell:

```bash
export PYTHONPATH="$PWD/src"
python -m pip install -r requirements-relay.txt
python -m unittest frontends.tests.gamespy.quic_relay.quic_relay_tests
umask 077
d=$(mktemp -d)
openssl rand -hex 32 > "$d/a"
openssl rand -hex 32 > "$d/b"

python -m frontends.gamespy.protocols.quic_relay.applications.server_launcher \
  --clients "$d/a" "$d/b" &
relay=$!
sleep 1
python -m frontends.gamespy.protocols.quic_relay.applications.player_launcher --server 127.0.0.1 \
  --client-key "$d/a" --bind 127.0.0.2 &
first=$!
python -m frontends.gamespy.protocols.quic_relay.applications.player_launcher --server 127.0.0.1 \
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

For separate hosts, bind the server to a reachable address and point each adapter at it with --server. The client verifies the shared certificate using unispy.invalid. The default client bind is 127.0.0.1.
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
