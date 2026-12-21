# GameSpy Patch Tracking and Arcade

Apply `common/migrations/publishers.sql` after the shared protocol schemas. Start the frontend gateway with the same backend configuration as the other protocols.

```sh
docker compose -f docker/compose/compose.yml up -d gamespy-pt gamespy-arcade
```

The default ports are 8085 for PT and 8110 for Arcade. Override `gamespy.json → servers.PT` and `gamespy.json → servers.Arcade` on the frontend. Hosts matter for preserved documents, search and ladder APIs. Forward the original `Host` header. Some clients include credentials in URLs. Keep the listener and its REST transport on a private network, terminate TLS where supported, and exclude query strings and bodies from access logs.

## Patch tracking

A new database has no published patches. A successful version check learns product, distribution and version identifiers. Operators publish targets in `gamespy.pt_current_versions` and links in `gamespy.pt_patch_routes`. Exact distribution targets take priority. For each target, exact source version wins first, then exact distribution. `any_start_version` and `any_distribution` explicitly opt into fallback routes. Products can be disabled and internal source versions get no patch.

| Request | Behavior |
| --- | --- |
| `GET /motd/vercheck.asp?productid=1&versionuniqueid=1` | Returns a GameSpy patch string. An unconfigured title replies `\newver\0\final\`. |
| `GET /motd/motd.asp?productid=1&versionuniqueid=1` | Records an empty-response usage beacon. |
| `GET /motd/validate.asp` | Checks `userid` and `email` against a current subscription. Optional `cookie` receives the legacy integer transform. |
| `GET /dlfileraw.asp?file=1` | Reads `gamespy.pt_files` and `gamespy.pt_file_mirrors` in one snapshot. Optional `gamename` selects an exact title before the generic empty name. |

Version checks support optional `distid`, `userid`, `uniqueid` and `gamename`. A check with an identity also records usage. HEAD on the version and beacon routes has no side effects. `pt_usage_state` tracks each product and installation, preferring `uniqueid` over `userid`. First reports count as installs, version changes as upgrades, and anonymous reports as uses. Every event contributes to `pt_usage_hourly.uses`. Set retention for `pt_usage_events` and `pt_usage_state` according to local privacy requirements.

## Arcade publications

Populate the following `gamespy` tables from trusted sources. Publish related rows in one transaction. There is no public content administration endpoint.

- `arcade_services` holds discovery selectors and modification times. The `detection` and `definition` columns are ordered JSON arrays of objects with string `key` and `value` fields. A null `product_ids` permits all products. An empty array hides a service from discovery. Explicit `full` and `files` requests still select enabled services by name.
- `arcade_service_files` contains binary data and display order. Supply the exact file MD5 from `python -m frontends.verification.prepare md5` in the `md5` column when publishing or replacing a file. `/software/services/index.aspx` supports `modified`, `detect`, `full` and `files`. Define `rsrcvers` in the service definition for `resource.ver` and `<service>/rsrc2.dir`. A file can be requested with or without its `file_set_version` prefix.
- `arcade_documents` stores bytes, MIME type and cache policy by lowercase host, path and raw query without `?`. The latest exact capture wins. Case and trailing slash aliases for extensionless paths require unambiguous bytes. Only publish trusted web content.
- `arcade_file_publications` selects which PT files can redirect through `/download.aspx`. The first ordered mirror supplies the URL. Both services share `/dlfileraw.asp` and its file records. PT additionally enforces the oldest client line and mirror limits.
- `pt_subscriptions` gives both services a consistent view of active tiers and feature IDs. `gameservers=1` selects the server feature subset. Tier 0 is basic. Expired rows grant nothing.

## Profiles and storage limits

`/software/imglib/` accepts authenticated binary user files up to 64 KiB and profile images up to 2 MiB. Portraits must be 96 by 96 pixels and icons 20 by 16 pixels. Accepted JPEG, PNG, GIF, BMP and supported PSD composites are re-encoded as JPEG. Upload paths are derived from the authenticated profile. Public file paths use the profile ID split into millions, thousands and units, followed by a filename or five-digit image number.

`/software/chatclubs/club.aspx` provides owner-only room management using the existing profile verifier. Add `arcade.user_rooms.create` to subscription capabilities for eligible room creators. A profile may own five rooms. Private passwords require `common/credentials/gamespy/arcade.room_key` on every backend worker, containing the same protected Fernet key. Without this key public rooms remain available. The HTTP directory is independent of live PeerChat policy replication.

`/crashupload.aspx` accepts private reports of up to 8 MiB. Storage stops at 1024 reports or 256 MiB of bodies. Restrict access to `arcade_crash_reports` and arrange retention or archival to release capacity.

## Arena and RA3

For `<game>.arenasdk.gamespy.com`, publish `arcade_arena_ladders` and `arcade_arena_endpoints`. Supply `arcade_arena_teams` and optional `arcade_arena_members` for a team snapshot, or set all three `atlas_` binding columns on an endpoint for live Atlas player standings. `/ladderstats.sdk` handles `action=COUNT` and `/ladderrank.sdk` returns ranks for a profile across two requested ladders.

Set `CONFIG.gamespy.arcade.ra3_ratings=1` on the backend for `redalert3services.gamespy.com/GetPlayerLadderRatings.aspx`. The `gp` parameter must be an active Python GP ticket in the shared PostgreSQL database. This endpoint respects account and partner restrictions, reads `redalert3pc` Atlas version 5 player statistics and returns ranks for `Ranked_1v1` and `Ranked_2v2`. It never falls back to an archived page.

The service supports host-scoped captures, search, selected portal redirects, and SDK data. Historical web assets must be provided by the operator. The original Rust service's full template-specific portal rewriting and archive publication tooling are outside this implementation.
