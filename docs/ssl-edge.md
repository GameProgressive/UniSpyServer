# SSL Edge

SSL Edge terminates incoming TLS and forwards the decrypted byte stream to
one configured TCP service. The shared frontend runtime limits workers and
registers the listener as SSLEdge under the common protocol. Keep the
plaintext upstream on loopback or a trusted, isolated network.

## Direct protocol listeners

The handshake, certificate selection and record processing live in
`frontends.library.network.tls`. Each service launcher chooses its own policy.

| Listener | TLS policy |
| --- | --- |
| FESL and FESLServer | Set `CONFIG.ea.fesl.tls=1` to enable TLS. |
| BlazeRedirector | Requires TLS under `CONFIG.ea.blaze_redirector`. |
| NP | Uses the shared TLS identity. NPUDP is unchanged. |
| GameSpy WebServices | Set `CONFIG.gamespy.webservices.tls=1` for direct HTTPS. |

FESL, BlazeRedirector and WebServices use the shared identity. Legacy handshakes require explicit opt-in. NP uses modern TLS only.

Direct HTTPS uses the configured WebServices port and replaces plaintext
HTTP on that socket. Keep direct HTTPS disabled on the plaintext upstream
of a shared port 443 proxy. The proxy supports optional DNAS routing.

## Enable the listener

The combined frontend leaves SSL Edge disabled unless it finds an SSLEdge
entry in the servers configuration or CONFIG.common.ssl_edge.enabled is true.
An explicit false disables it even when the entry exists. To try modern TLS
locally, point the built-in upstream address at your WebServices listener.

```sh
export PYTHONPATH="$PWD/src"
# CONFIG.common.ssl_edge.enabled = 1
# CONFIG.common.ssl_edge.bind_addr = 127.0.0.1:8443
# CONFIG.common.ssl_edge.upstream_addr = 127.0.0.1:80
python -m frontends.app
```

Replace 80 with the WebServices port in your deployment. To run just this
listener alongside an existing frontend, use
`python -m frontends.deployments.ssl_edge.server_launcher`. This command starts the
listener explicitly. Provide a running backend for registration. Do not
run two listeners on the same address and port.

## Routing and limits

Use lowercase fields under `CONFIG.common.ssl_edge` for the tables below. The upstream
accepts a DNS hostname or literal IP and a port. Enclose IPv6 literals in
brackets. The configured destination is resolved at startup. Client SNI
and HTTP headers never supply the destination.

| Suffix | Default | Purpose |
| --- | --- | --- |
| BIND_ADDR | SSLEdge server entry or 0.0.0.0:443 | Listening IP and port |
| UPSTREAM_ADDR | 127.0.0.1:80 | Plaintext TCP target |
| SCE_DNAS_UPSTREAM_ADDR | Main upstream | Dedicated legacy DNAS target |
| UPSTREAM_PROXY_PROTOCOL | false | Prepend a PROXY v1 line to the main upstream only |
| MAX_CONNECTIONS | 128 | Maximum concurrent workers |
| MAX_HTTP_BYTES | 16777216 | Cumulative client application bytes per connection |
| CLIENT_HELLO_TIMEOUT_SECS | 5 | First byte for modern-only mode or complete classification for mixed mode |
| HANDSHAKE_TIMEOUT_SECS | 10 | TLS handshake after initial detection |
| UPSTREAM_CONNECT_TIMEOUT_SECS | 5 | Upstream DNS or connection budget |
| IDLE_TIMEOUT_SECS | 60 | Idle read limit per direction |
| WRITE_TIMEOUT_SECS | 30 | Maximum time for a buffered write |
| DRAIN_GRACE_SECS | 30 | Listener shutdown grace period |

Enable PROXY v1 only if the upstream understands it. Leave it disabled for
the ordinary GameSpy WebServices listener. For SAKE files, set MAX_HTTP_BYTES
above the desired upload size to allow for HTTP headers and multipart framing.

## Certificates and legacy clients

The listener uses the [shared frontend certificate](configuration.md#shared-frontend-tls-identity).
Modern connections require TLS 1.2 or later. Legacy handshakes use the same
RSA key when enabled. Legacy protocols and their obsolete cipher suites are unsuitable for protecting sensitive
traffic on a public network. The compatibility listener classifies console
handshakes before selecting an identity and a target. SSLv2-compatible
ClientHello framing is supported only for SSLv3 or TLS clients.

## Verify

```sh
PYTHONPATH=src python -m unittest frontends.tests.deployments.ssl_edge.ssl_edge_tests frontends.tests.deployments.ssl_edge.legacy_ssl_tests
```

The tests use disposable keys and local sockets. Verify the selected chains
and the application exchange on each target console before deployment.

## Docker Compose

The optional `ssl-edge` profile serves modern TLS on port 443. It forwards to `web:80`. Start
the database as usual, apply the [migration](partner-auth.md), then
run these commands from the repository root with Docker Compose v2.

```sh
docker compose -f docker/compose/compose.yml --profile ssl-edge up -d --build
```
