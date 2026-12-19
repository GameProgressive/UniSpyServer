# Shared Web frontend

Run `python -m frontends.web.app` from src with the frontend and relay configuration installed.
This starts all protocol groups and two loopback listeners (80 and 443). Use
`--http-port 19080 --https-port 19443` for unprivileged tests.
The normal standalone launchers still use their own sockets.

Each HTTP service is reachable via its lower-case registration name plus
`.unispy.test` (for example `nas.unispy.test`). Set DNS separately.
For additional exact host names, pass `--hosts hosts.json` with an object
such as `{"login.example.test":"NAS"}`. Exact hosts take precedence over
built-in suffix and path rules in router.py. Unmapped requests return 404.
Request processing uses the target client, logger, rate limiter and server ID.
Registration advertises the HTTP port. The startup table shows both entry ports.

The HTTPS listener uses the existing shared TLS identity. Clients must trust
the deployed identity for their host names. Test aliases do not grant certificate
trust. Keep the listeners on loopback for local testing. The relay control API
and Medius administration retain dedicated ports. Do not publish internal
management URLs via the shared router.
