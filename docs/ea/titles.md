# Crysis 2 PC and Blaze Redirector

Apply `common/migrations/ea.sql` as part of the normal database upgrade. The HTTP and TCP listeners use the shared protocol gateway.

## Crysis 2 PC

The default HTTP port is 8099. The telemetry endpoint accepts POST on `/mycrysislite_dev/telemetry/filestore.php`, `/~cryuser/telemetry/filestore.php` and `/~steven/telemetry/filestore.php`. Send raw bytes with query parameters `filename`, `client`, `session2`, `platform`, `isserver` and `append`. Optional fields are `isstream` and `tags`. Flags accept 0, 1, true or false.

The service hashes the length-prefixed identity fields and server flag to select the logical file. PostgreSQL atomically updates `ea.crysis2_telemetry_files` and records the write in `ea.crysis2_telemetry_uploads`. A rejected append changes neither table. `UNISPY_CRYSIS2_MAX_UPLOAD_BYTES` limits both individual uploads and accumulated files to at most 67108864 bytes by default. Protect these tables as private data and set a retention policy for the upload history.

GET and HEAD under `/webdata/pc/` serve a fixed set of resources. The backend checks live overrides in `ea.crysis2_webdata(name, body)` for each request. Publish at most 64 rows. Supply a single UTF-8 source or packed version per resource.

| Resource | Source | Default |
| --- | --- | --- |
| `rss-<locale>.xml` | Atom feed with a first entry containing title and summary | English fallback |
| `permissions.xml` | permissions XML | Built-in list |
| `playlists.szxml` | `playlists.xml` | Empty PlaylistRSS |
| `variants.szxml` | `variants.xml` | Empty VariantsRSS |
| `mycrysistos-<locale>.sztxt` | matching .txt with a positive VERSION number on the first line | Missing |
| `datapatch.szxml` | `datapatch.xml` | Missing unless configured |
| `anticheatconfig.szxml` | `anticheatconfig.xml` | Missing |

The plaintext names for playlists, variants and terms are aliases that return the packed response. To generate a datapatch without a database override, set `UNISPY_CRYSIS2_DATAPATCH_CVARS` to comma-separated `name=value` items. Datapatch and anti-cheat resources require operator-provided key material in the EA frontend environment, each value encoding 37 bytes as hex.

- `UNISPY_CRYSIS2_DATAPATCH_KEY_HEX` and `UNISPY_CRYSIS2_DATAPATCH_SALT_HEX`
- `UNISPY_CRYSIS2_ANTICHEAT_KEY_HEX` and `UNISPY_CRYSIS2_ANTICHEAT_SALT_HEX`

The legacy compressed envelope is for client compatibility only. Invalid, oversized, duplicate or unreadable publications return 503. Absent resources return 404.

## Blaze Redirector

The TLS listener uses port 42127 by default. Supply the frontend with paths to a PEM certificate and key via `UNISPY_BLAZE_REDIRECTOR_TLS_CERT_FILE` and `UNISPY_BLAZE_REDIRECTOR_TLS_KEY_FILE`. Set the following on the backend to advertise the destination server.

- `UNISPY_BLAZE_REDIRECTOR_SERVER_INSTANCE_HOST` specifies a DNS hostname or IP address.
- `UNISPY_BLAZE_REDIRECTOR_SERVER_INSTANCE_PORT` specifies a port from 1 through 65535.
- `UNISPY_BLAZE_REDIRECTOR_SERVER_INSTANCE_SECURE` specifies whether the destination uses TLS.
- `UNISPY_BLAZE_REDIRECTOR_MAX_FRAME_BYTES` limits Fire payloads to 1048576 bytes by default. Keep this setting consistent on the gateway and backend.

Only component 5 command 1 (GetServerInstance) receives a reply. The service preserves the Fire sequence, user and optional context. Other components need their own server. Invalid framing or unavailable destination configuration closes the connection.
