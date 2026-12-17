# Nintendo DWC GameStats2

GameStats2 registers under protocol `dwc` and listens on port 18087 by
default. Use `CONFIG.nintendo_wifi_connection.nintendo_wifi_connection.services=GameStats2` to run only this listener,
or add GameStats2 to a list of DWC listeners. Set
`nintendo_wifi_connection.json → servers.GameStats2` on the frontend to select an address and
port.

## Provision titles

The DWC migration creates four empty GameStats2 tables. A title requires a
52-byte key consisting of a 20-byte ASCII salt followed by four eight-digit
hexadecimal constants. The third constant, the cipher modulus, must be nonzero.
Keep keys outside source control. Restrict database access to this catalog.

Use a private three-column TSV file with the game name, full ranking key and
enabled flag. The following command expects no header and double-quoted
fields where needed. Import once into an empty catalog.

```sh
psql -X -v ON_ERROR_STOP=1 -c "\copy dwc.gamestats2_titles(gamename,ranking_key,enabled) FROM STDIN WITH (FORMAT csv, DELIMITER E'\t')" < "$PRIVATE_TITLES_TSV"
```

For a private copy of the Rust GameStats2 title seed, extract only the data
between the COPY line and terminator. The following pipeline avoids executing
the SQL in the supplied file.

```sh
awk '/^COPY dwc_gamestats2_titles /{records=1;next} /^\\\.$/{exit} records' "$SEED" |
    psql -X -v ON_ERROR_STOP=1 -c "\copy dwc.gamestats2_titles(gamename,ranking_key,enabled) FROM STDIN WITH (FORMAT csv, DELIMITER E'\t')"
```

The backend reads enabled titles on demand. Title lookup is case-insensitive.
`CONFIG.nintendo_wifi_connection.game_stats_2.titles` optionally provides comma-separated
`gamename:key` entries and overrides database rows, including disabled
ones. Remove matching overrides when disabling a title. Unknown titles return 404.

## Ranking protocol

The client starts a GET request with a numeric pid on any ranking endpoint.
The server returns a 32-byte alphanumeric challenge. The client hashes the
title salt followed by the challenge with SHA-1. Its second GET to the same
endpoint supplies the hex digest in `hash` and URL-safe Base64 packet in
`data`, keeping the same `pid`. Each challenge is scoped to a
title, endpoint and pid. A failed proof consumes the challenge. The default
lifetime is 120 seconds. Set `CONFIG.nintendo_wifi_connection.game_stats_2.challenge_ttl_secs`
on the backend to change it. GameStats2 verifies the legacy game protocol
proof. It does not independently authenticate ownership of the supplied pid.

| Path | Operation |
| --- | --- |
| /{title}/web/client/put.asp and put2.asp | Replace a signed 32-bit score and up to 764 opaque bytes per profile and category |
| /{title}/web/client/get.asp and get2.asp | Request personal placement, top, near, friends, near high or near low rankings |
| /{title}/web/admin/getcsv.asp | Export scores as tab-separated text for an allowed operator |

Rankings support categories 0 through 1000, region masks and a time window.
Most queries return up to 30 rows. Friends requests can include 64 distinct
friends plus the requester. Use lowercase title names in
`dwc.gamestats2_bans` and a positive region_mask to exclude profiles
from matching regions. Dedicated Pokémon paths dispatch directly to the
local GTS or Plaza backend.

## Restrict exports

Production is the default. The backend denies exports unless the frontend's
observed client IP appears in `CONFIG.nintendo_wifi_connection.game_stats_2.admin_allowed_ips`
as an exact, comma-separated IPv4 or IPv6 address. A shared reverse proxy
or SSL Edge address would authorize every client behind it. Keep that address
off the list. Setting `CONFIG.nintendo_wifi_connection.game_stats_2.environment=development`
allows unrestricted export and is suitable only on an isolated test network.

The optional query parameters are sort (0 ascending or 1 descending), region
(default 255), pid, category, limit (default 100 and maximum 5000) and since
(UTC date and time in YYYY-MM-DD-HH-MM-SS format). Each output row contains
pid, category, region and timestamp in one field, score and URL-safe Base64 data.
