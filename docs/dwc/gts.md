# Pokémon GTS

The DWC backend implements the Generation IV and V Global Trade Station
and Battle Tower or Battle Subway. Both the GameStats2 listener and the
dedicated PokemonGTS listener dispatch the same paths locally. They use the
same PostgreSQL data, so an exchange can survive a frontend restart.

## Setup

Apply the DWC migration as part of the server upgrade. Select PokemonGTS, GameStats2,
or both in CONFIG.nintendo_wifi_connection.nintendo_wifi_connection.services on the frontend. The dedicated listener
defaults to port 8087 and accepts nintendo_wifi_connection.json → servers.PokemonGTS.

Configure the title keys on the **backend** through a private runtime secret
store. Supply the exact protocol string the client prefixes to its challenge.
Each generation requires its own key. A missing key returns HTTP 503 for that
generation. No title keys or game data ship with this module.

| Generation | Backend setting | URL prefix | Exchange record | Post / offer upload |
| --- | --- | --- | --- | --- |
| IV | common/credentials/dwc/pkmn_gts.gen4_key | /pokemondpds | 292 bytes | 292 / 296 bytes |
| V | common/credentials/dwc/pkmn_gts.gen5_key | /syachi2ds/web | 296 bytes | 432 / 432 bytes |

## Protocol

Start each operation with a GET on its exact path and a decimal pid in
the unsigned 32-bit range. The reply is a 32-character challenge. Send
a second GET to the same path with pid, hash and data. The hash is the
hexadecimal SHA-1 digest of the title key followed by the challenge.
The data field carries the legacy GameStats packet in padded URL-safe
Base64. A complete proof attempt consumes the challenge even on hash
or packet failure. Clients receive fixed-width error text for protocol
errors and binary data for successful requests.

The title proof checks compatibility with the legacy protocol. It cannot
establish ownership of the supplied pid. Keep this service on a trusted
network or behind an access policy appropriate for the players.

Append the operation name and .asp to the indicated directory.

| Directory | Operations |
| --- | --- |
| common | setProfile |
| worldexchange | info, result, get, delete, return, post, post_finish, search, exchange, exchange_finish |
| battletower | info, roomnum, upload, download |

Depositors upload a record and confirm it with post_finish. A search returns
up to seven available records from the same generation. An offer checks both
players' requested species, gender and level, then reserves one listing for
30 seconds. A replacement reservation invalidates the previous buyer's
confirmation. Pending operations expire after five minutes. Exchange
confirmation writes the incoming record and both history entries in one
transaction. The depositor uses result and delete to collect it, or return
to cancel an unclaimed deposit.

Battle uploads use 10 ranks and 50 rooms per generation. Downloads contain
seven opponents followed by 30 leader profile slots. Only seven-win uploads
replace the leader profile. Each rank and room can hold 4,096 participants.

## Optional backend policy

| Setting | Behavior |
| --- | --- |
| CONFIG.nintendo_wifi_connection.pokemon_global_trade_station.wrapper_token_ttl_secs | Positive lifetime in seconds, default 300. GTS and Plaza share a limit of 16,384 outstanding challenges. |
| CONFIG.nintendo_wifi_connection.pokemon_global_trade_station.info_mode | available by default, or maintenance or crowded for the info replies |
| CONFIG.nintendo_wifi_connection.pokemon_global_trade_station.result_mode | normal by default, or generic-error for the communication-error result |
| CONFIG.nintendo_wifi_connection.pokemon_global_trade_station.fled_after_secs | Optional nonnegative age in seconds. The next result check removes the expired listing and reports that it fled. |

The adapter validates packet layouts and trade criteria. Opaque creature
data and the Gen V validation trailer are preserved or skipped as in the
reference service. Full game legality and original matching policies remain
unverified. Restrict database access and define retention for stored profiles,
deposits and trade history before admitting real players.

## Tests

The dwc_gts_tests module uses client-side codec vectors and synthetic
records for both generations. The database tests require the disposable CI
database with CONFIG.unittest.test.postgres=1. They exercise concurrent buyers,
duplicate confirmations, transaction rollback and battle room updates.
