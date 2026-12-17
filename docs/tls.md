# Listener TLS

The handshake, certificate selection and record processing live in
`frontends.library.network.tls`. Each service launcher chooses its own policy.

| Listener | TLS policy |
| --- | --- |
| FESL and FESLServer | Set `CONFIG.electronic_arts.fesl.tls=1` to enable TLS. |
| BlazeRedirector | Requires TLS under `CONFIG.electronic_arts.blaze_redirector`. |
| NP | Uses the shared TLS identity. NPUDP is unchanged. |
| GameSpy WebServices | Set `CONFIG.gamespy.webservices.tls=1` for direct HTTPS. |

FESL, BlazeRedirector and WebServices use the shared identity. Legacy handshakes require explicit opt-in. NP uses modern TLS only.

Each listener uses one certificate and key for both modern and enabled
legacy handshakes. The shared identity is embedded in Python and is public.
Client fingerprints select legacy framing only. GameSpy Web Auth credentials
are separate and retain their existing configuration and signing flow.

Use HttpsService for HTTP and SSLService for raw TCP. Both use network/tls
inside bounded workers. For HTTPS on port 443, set the WebServices listening
port to 443 and set `UNISPY_WEB_PORT=443` in Compose. This replaces plaintext HTTP on that socket.
Use separate endpoints or an external proxy for shared-port routing and PROXY headers.
Set allow_legacy only for listeners requiring legacy clients on isolated networks.
