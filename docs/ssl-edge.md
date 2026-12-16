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
| FESL and FESLServer | Set `ea.json → options.fesl.tls=1` to enable TLS. |
| BlazeRedirector | Requires TLS under `ea.json → options.blaze_redirector`. |
| NP | Requires `sce.json → options.np.tls_cert` and `sce.json → options.np.tls_key`. NPUDP is unchanged. |
| GameSpy WebServices | Set `gamespy.json → options.webservices.tls=1` for direct HTTPS. |

For FESL, BlazeRedirector and WebServices, append `TLS_CERT_FILE` and
`TLS_KEY_FILE` to the service prefix, for example
`gamespy.json → options.webservices.tls_cert_file` and `gamespy.json → options.webservices.tls_key_file`.
Legacy handshakes require explicit opt-in via the same prefix and
`ALLOW_LEGACY=1`. NP uses modern TLS only.

Direct HTTPS uses the configured WebServices port and replaces plaintext
HTTP on that socket. Keep direct HTTPS disabled on the plaintext upstream
of a shared port 443 proxy. The proxy supports separate console identities,
SNI certificates and optional DNAS routing.

## Enable the listener

The combined frontend leaves SSL Edge disabled unless it finds an SSLEdge
entry in the servers configuration or ssl_edge.json → options.ssl_edge.enabled is true.
An explicit false disables it even when the entry exists. To try modern TLS
locally, point the following JSON settings at
your certificate chain, private key and running WebServices listener.

```sh
export PYTHONPATH="$PWD/src"
# ssl_edge.json → options.ssl_edge.enabled = 1
# ssl_edge.json → options.ssl_edge.bind_addr = 127.0.0.1:8443
# ssl_edge.json → options.ssl_edge.upstream_addr = 127.0.0.1:80
# ssl_edge.json → options.ssl_edge.modern_cert_file = /run/certs/service-chain.pem
# ssl_edge.json → options.ssl_edge.modern_key_file = /run/certs/service-key.pem
python -m frontends.app
```

Replace 80 with the WebServices port in your deployment. To run just this
listener alongside an existing frontend, use
`python -m frontends.deployments.ssl_edge.server_launcher`. This command starts the
listener explicitly. Provide a running backend for registration. Do not
run two listeners on the same address and port.

## Routing and limits

Use lowercase fields under `ssl_edge.json → options.ssl_edge` for the tables below. The upstream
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

Supply PEM certificate chains in leaf-first order, with a matching private key
readable only by the service. Mount files read-only and restart after rotation.
Use a modern certificate trusted by your intended clients. Modern TLS uses
the Python standard library with a TLS 1.2 minimum. Each certificate prefix
in the table denotes a pair of JSON fields ending in
`cert_file` and `key_file`.

| Field prefix (lowercase) | Use |
| --- | --- |
| MODERN_ | Modern default, including clients without SNI |
| Empty | Legacy default, also the modern fallback when usable |
| NDS_ | Nintendo DS and DSi |
| SCE_DNAS_ | SCE DNAS |
| GAMESPY_ | Legacy GameSpy SDK |
| TLS_RECORD_ | Other legacy TLS record clients without an exact SNI match |

MODERN_HOST_CERTS and HOST_CERTS take separate, comma-delimited lists of
`hostname=cert_path:key_path` entries for modern and legacy clients.
Hostnames match exactly, ignoring case. Modern host-only configurations
reject unknown or absent SNI. Dedicated console identities take precedence
over the legacy host map. Load only certificates required by your deployment.

Legacy protocols are disabled by default. To serve an isolated test network
that requires SSLv3 or TLS 1.0, set ALLOW_LEGACY=1 and supply CERT_FILE and
KEY_FILE for an RSA identity. Use dedicated test credentials. These protocols
and their obsolete cipher suites are unsuitable for protecting sensitive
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

The optional `ssl-edge` profile serves modern TLS on port 443. It mounts
`fullchain.pem` and `privkey.pem` from the host directory
`UNISPY_SSL_EDGE_CERT_DIR` (default `/etc/unispy/ssl-edge`) read-only. Keep
the directory outside the project checkout. It forwards to `web:80`. Start
the database and Redis as usual, apply the [migration](partner-auth.md), then
run these commands from the repository root with Docker Compose v2.

```sh
docker compose -f docker/compose/compose.yml --profile ssl-edge up -d --build
```
