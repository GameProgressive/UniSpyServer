# Tony Hawk and Team17 HTTP content

Restrict the backend to trusted frontends. The base installation supplies empty Underground vaults. Load the [test data](../database.md#test-data) for sample welcome messages in a disposable database. Publish only content you can distribute.

```sh
docker compose -f docker/compose/compose.yml up -d activision team17
curl -H 'Host: www.thugonline.com' http://127.0.0.1:8112/levels/dir_list.txt
curl -H 'Host: www.team17.com' http://127.0.0.1:8113/gamespy/web/motd/1073/english
```

The default ports can be changed with `activision.json → servers.TonyHawk` and `team17.json → servers.Team17`. Both services support GET and HEAD. The HTTP Host header selects a publication. PostgreSQL commits become visible to subsequent requests.

## Tony Hawk Underground

Hosts `www.thugonline.com` and `www.thug2online.com` have independent paths and MOTD formats. The first host accepts multipart POST to `/cgi-bin/upload2.pl`. Only approved files appear in `/<root>/Community/dir_list.txt`. The native CRC covers the uploaded bytes after lowercasing ASCII and converting forward slashes to backslashes. This checksum provides no account authentication.

| Root | File type | Required metadata |
| --- | --- | --- |
| levels | cap | width, height, num_pieces, num_gaps, num_goals, theme, tod_script |
| skaters | cas | is_male |
| goals | cag | num_goals |
| tricks | cat | score |

Each upload supplies the binary file in `filename`, plus `filetype`, `player`, `description`, `uniqueid`, `checksum` and the metadata above. The file size limit is 80 KiB and the form limit is 96 KiB. Uploads receive a server-generated filename. Quotas cover pending and published files together. Default limits are 64 MiB, 10,000 files and six attempts per peer in a 60-second window. Exhausted storage returns 507 and rate-limited requests return 429.

Review pending rows from a trusted operator session. The public HTTP listener provides no approval method. Treat every upload as untrusted, including the player and unique ID fields.

```sql
SELECT root, filename, upload, octet_length(body) AS size
FROM activision.th_uploads WHERE NOT published ORDER BY created_at;
```

For the legacy verifier client only, an operator can add its exact IP address to `activision.th_reviewers(client_ip)`. The allowlist starts empty. Reviewers can read `/<root>/uploads.txt` and the pending file at `/<root>/<filename>`, including a colon-delimited listing suffix. Keep this feature disabled behind a shared proxy address. After inspection, approve a single item using psql variables `root` and `filename`.

```sql
UPDATE activision.th_uploads SET published=true
WHERE root=:'root' AND filename=:'filename' AND NOT published
RETURNING root, filename;
```

### Replace the publication

Run the following command in the backend environment. It validates a JSON catalogue and atomically replaces the assets, vault configuration and policy limits. Player uploads and reviewer addresses survive the replacement.

```sh
PYTHONPATH=src python -m frontends.publication tony_hawk /path/to/catalog.json /path/to/tony_hawk.prepared.json
PYTHONPATH=src python -m backends.protocols.activision.tony_hawk.catalog /path/to/tony_hawk.prepared.json
```

A minimal catalogue may contain the following entries.

```json
{
  "motds": [
    {"host":"www.thugonline.com","path":"/motd.txt","format":"thug","message":"Welcome."},
    {"host":"www.thug2online.com","path":"/motd.dat","format":"thug2","message":"Welcome."}
  ],
  "assets": [],
  "vaults": [{"root":"levels","filetype":"cap"}],
  "upload_quota_bytes":67108864,
  "upload_quota_files":10000,
  "uploads_per_minute":6
}
```

Assets take `host`, `path` and a relative `file` below the catalogue directory. THUG2 messages may include a relative `payload_file`. The importer limits catalogue JSON to 256 KiB, generated and static assets to 4,096 entries and their total size to 16 MiB. Each file under `/faces/` must fit in 32 KiB. The importer generates the root directory from Community and each published category with a `dir_list.txt`.

## Team17

Team17 matches normalized host and exact, case-sensitive path. Both the title and resource must be enabled. Queries are ignored. The sample welcome paths on `www.team17.com` are `/gamespy/web/motd/1073/english` and `/gamespy/wormsforts/motd/70/english`.

The first command inserts only missing entries. Use the second command to update supplied keys and preserve other entries. The catalogue limit is 16 MiB. Duplicate normalized keys are rejected on explicit replacement. A failed import rolls back the entire batch.

```sh
PYTHONPATH=src python -m frontends.publication team17 /path/to/catalog.json /path/to/team17.prepared.json
PYTHONPATH=src python -m backends.protocols.team17.content /path/to/team17.prepared.json
PYTHONPATH=src python -m backends.protocols.team17.content --replace /path/to/team17.prepared.json
```

Provide either `body` for UTF-8 text or `body_base64` for exact bytes, including legacy encoded text. Content type defaults to `text/plain; charset=windows-1252`, cache policy to `no-cache` and enabled to true.

```json
{
  "titles": [{"title_key":"demo","display_name":"Example"}],
  "resources": [
    {"title_key":"demo","host":"content.example.test","path":"/motd","body":"Hello\r\n"},
    {"title_key":"demo","host":"content.example.test","path":"/blob","body_base64":"AAEC/w==","content_type":"application/octet-stream"}
  ]
}
```
