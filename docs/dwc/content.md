# Nintendo DLS1 and WiiApp

DLS1 and WAPP serve content from PostgreSQL. A new installation has an empty
catalog. Publish your own files after applying the DWC migration. The frontends
listen on separate
ports. Set `CONFIG.nintendo_wifi_connection.nintendo_wifi_connection.services=NAS,DLS1,WAPP` to select these listeners.

## Configuration

| Process | Variable | Purpose |
| --- | --- | --- |
| Frontend | nintendo_wifi_connection.json → servers.DLS1 | DLS1 HTTP address, default 0.0.0.0:8091 |
| Frontend | nintendo_wifi_connection.json → servers.WAPP | WAPP HTTP address, default 0.0.0.0:8098 |
| Backend | CONFIG.nintendo_wifi_connection.nintendo_authentication_server.dls1_host | DLS1 hostname and optional port returned by NAS service location |
| Backend | CONFIG.nintendo_wifi_connection.dls1.public_url | Public URL for X-DLS-Host, otherwise derived from the Host header |
| Backend | CONFIG.nintendo_wifi_connection.dls1.environment | development (default) or production, each with its own content and policies |
| Backend | CONFIG.nintendo_wifi_connection.dls1.require_title_policy | Set true to reject downloads unless a matching policy exists |
| Backend | CONFIG.nintendo_wifi_connection.dls1.internal_token | Bearer token for DLS1 publication and policy updates |
| Backend | CONFIG.nintendo_wifi_connection.wapp.internal_token | Bearer token for WAPP publication |

Set the public URL explicitly behind a proxy. Route management paths on
each frontend only through a private TLS endpoint. Supply separate, random
operator tokens from your secret store. Management endpoints return 404 when
the corresponding token is unset and 401 for a missing or incorrect bearer
credential. Use `Authorization: Bearer <operator token>` and
`Content-Type: application/json` for each publication. Successful writes
return 204.

## DLS1

POST `/internal/dls1/policies` on the DLS1 listener to set a policy for a
four-character alphanumeric game code.

```json
{"gamecd":"TEST","selection_mode":"standard","force_single_count":false,"enabled":true}
```

An optional `password` sets the title passcode. Omitting it on replacement
clears the passcode. Only its SHA-256 digest is stored. Legacy clients send
the passcode as `passwd`, so use a protected connection. Disabled titles and
incorrect passcodes receive 403.

POST `/internal/dls1/content` to publish or replace a file. This example
publishes five bytes containing the word hello.

```json
{"gamecd":"TEST","filename":"gift1","description":"Gift","attrs":["a","",""],"body_base64":"aGVsbG8="}
```

The decoded limit is 3 MiB. Filenames, descriptions and each of the three
attributes allow 32, 136 and 10 characters respectively. Optional
`starts_at` and `ends_at` are inclusive Unix timestamps in seconds.
DELETE `/internal/dls1/content/TEST/gift1` withdraws this file.

Clients POST ordinary URL-encoded forms to `/download`. All three actions
respect the release window and nonempty `attr1`, `attr2` and `attr3` filters.

| Form | Result |
| --- | --- |
| action=count&gamecd=TEST | Decimal count, or 1 for a force_single_count policy |
| action=list&gamecd=TEST&attr1=a&offset=0&num=1 | First matching record in filename order, tab-separated with a CRLF terminator |
| action=contents&gamecd=TEST&contents=gift1 | Raw bytes with application/x-dsdl, or 404 when unavailable |

With `selection_mode=token_date_single`, list returns one matching entry.
Supply the NAS service token as `token`. The console day of year recorded by
NAS selects the file, with January 1 selecting the first and later dates
wrapping around the catalog. An unavailable token or invalid console clock
selects a random entry. This selection affects listing only. It does not
restrict downloads by filename.

## WAPP

POST `/internal/wapp/assets` on the WAPP listener to publish or replace
a file. The maximum JSON request is 16 MiB including Base64 overhead.

```json
{"path":"address/078.alas","body_base64":"YWxhcw==","content_type":"application/octet-stream","last_modified":"Sun, 06 Sep 2026 12:00:00 GMT"}
```

Paths allow up to 240 ASCII bytes. Empty components, dot segments,
backslashes and reserved internal paths are rejected. Omit `last_modified`
to use the publication time. EULA pages, address lists, announcements and
other published files support GET and HEAD at their paths. Unknown files
return 404. For conditional requests, If-None-Match takes precedence over
If-Modified-Since. A cache hit returns 304 with the ETag and Last-Modified
headers and no body.
