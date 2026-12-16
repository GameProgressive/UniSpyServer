# Website API

Select `PublicAPI` in `frontend.json → options.publishers.services`. The default is `127.0.0.1:8114` to leave 8100 available for C&C. Use `public_api.json → options.public_api.bind` to override the address. Publish only the read routes through the website proxy. Public reads use JSON and permit cross-origin access. Keep claims private and disable request logging for credentials.

| GET path | Source and behavior |
| --- | --- |
| /healthz | HTTP handler status |
| /v1/games and /v1/games/{slug} | Enabled GameSpy games, keyed by lowercase gamename. Optional editorial metadata from public_api.catalog. |
| /v1/servers and /v1/servers/{id} | Available QR rows updated in the past five minutes. Only selected settings, players and teams are returned. |
| /v1/players/countries | Online GP profiles and active EA users. Missing country codes count as unknown. |
| /v1/leaderboards/{slug} | ATLAS player standings with global ranks, search, zero-based page and page_size (1–100, default 25). |
| /v1/leaderboards/{slug}/players/{player_id} | Player summary. No match history is inferred from totals. |
| /v1/stats/overview and /v1/stats/regions | Live counts and profile country distribution. Countries come from stored codes without IP geolocation. |
| /v1/competitions | Scheduled DWC Mario Kart Wii events. |
| /v1/events | Server-sent ready and change events. A bounded one-minute stream polls a summary every five seconds and supports Last-Event-ID on reconnect. |

Standings prefer Ranked_1v1, then Overall, then Ranked_2v2. The latest version for each player supplies rating and wins. A missing board returns 404. Event updates are coarse refresh hints. Changes that leave sampled counts and timestamps unchanged can require an explicit refresh.

## Private ownership

Use `public_api.json → options.public_api.service_token` on the backend with a separate random value at least 32 characters long. An unset or short token disables the claims routes. A trusted website service authenticates with this Bearer token and supplies the authenticated user's stable subject. Never give the service token to browsers.

- `GET /v1/claims?sub=...` lists that subject's profiles.
- `POST /v1/claims` accepts JSON fields sub, uniquenick and password. The backend checks the existing GameSpy verifier and stores only the linkage. A first claim returns 201, a repeat returns 200 and conflicting ownership returns 409.
- `DELETE /v1/claims/{id}?sub=...` deletes only the subject's own claim. Success returns 204.

Use a protected transport throughout the claims path. The website service is responsible for authenticating the subject and limiting attempts. The legacy GameSpy verifier remains unchanged.
