# Pokémon services

The Python DWC launcher registers separate HTTP services for Plaza, validation
and Game Sync. Global Terminal uses two TCP listeners. Keep credentials and content outside the checkout.
All examples below use operator-provided secrets and synthetic data.

| Registry name | Default | Main route or framing |
| --- | --- | --- |
| PokemonGlobalTerminalGen4 | TCP 12400 | Gen IV packets with the fixed byte permutation |
| PokemonGlobalTerminalGen5 | TCP 12401 | Gen V packets |
| PokemonPlaza | HTTP 8092 | `/pokemondpds/web/enc/lobby/*.asp` |
| PokemonValidation | HTTP 8088 | `POST /pokemon/validate` |
| PokemonGameSync | HTTP 8089 | `GET` and `POST /dsio/gw` |

Use `nintendo_wifi_connection.json → servers.PokemonGlobalTerminalGen4`, `nintendo_wifi_connection.json → servers.PokemonGlobalTerminalGen5`,
`nintendo_wifi_connection.json → servers.PokemonPlaza`, `nintendo_wifi_connection.json → servers.PokemonValidation` or `nintendo_wifi_connection.json → servers.PokemonGameSync`
on the frontend to change the listener addresses. The configuration below
belongs on the backend. The separate [GTS guide](gts.md) covers trading and
battle facilities.

## Global Terminal

Each connection handles one little-endian length-prefixed request. The length
includes its own four bytes. The opcode selects the exact frame size within
320–7820 bytes. Invalid frames close the connection. Supported requests
include Gen IV box and dress-up sharing, Gen V musicals and both generations'
battle video uploads, searches, views and save notifications. Search results
use generation-specific filters. Popularity starts at five, increases by one
per view or save and has a seven-day half-life.

Gen IV trainer rankings require a previous period and an active period. Each
contains three record types in the order expected by the title. Periods cannot
overlap. On an empty test installation, a sample configuration is

```sql
INSERT INTO dwc.pkmn_trainer_periods (starts_at, ends_at, record_types)
VALUES
    (now() - interval '8 days', now() - interval '1 day', ARRAY[1,2,3]),
    (now() - interval '1 day', now() + interval '6 days', ARRAY[4,5,6]);
```

Publish subsequent periods before the current one ends. A submission replaces
that player's score for each record type in the active period. The report
aggregates trainer class, birth month and favourite species. It includes
scores for the previous period and team order for the current period.
Only the two latest periods' scores are retained on the next submission.
This service accepts opaque user content. It does not supply moderation, an
official schedule or cryptographic verification of Gen V video signatures.

## Plaza

Set `CONFIG.nintendo_wifi_connection.pokemon_plaza.key` to the title's GameStats wrapper key and optionally
`CONFIG.nintendo_wifi_connection.pokemon_plaza.wrapper_token_ttl_secs` (default 300). The signed query
exchange shares the GTS codec. Tokens are bound to the PID and path and
consumed once. GameStats2 also routes Plaza requests. `checkProfile.asp`
and `submitQuestionnaire.asp` persist profiles and replies. `getSchedule.asp`,
`getVIP.asp` and `getQuestionnaire.asp` need a published runtime state.

Set `CONFIG.nintendo_wifi_connection.pokemon_plaza.internal_token` to enable the private publication
endpoint on the Plaza listener. Restrict it to the trusted management network.
POST JSON to `/internal/pkmn-plaza/runtime-state` with a Bearer token. A first
update must include all three fields. Later updates replace only the supplied
fields in one transaction. A partial initialization returns HTTP 409.
An example from a trusted management process follows.

```python
import os
import requests

question = dict(
    question_serial_no=1, question_no=2, question_sentence="Play today?",
    answers=["Yes", "No", "Maybe"], multi_language_summarize_flags=[0] * 12,
    is_special_week=False,
)
state = dict(
    schedule=dict(lock_time=900, random=1, room_flag=0, room_type=1, season=0,
                  schedule_records=[dict(time=900, event="Close")]),
    vip_records=[],
    questionnaire=dict(current_questionnaire_record=question,
                       last_questionnaire_record=question,
                       last_result=[0,0,0], last_multi_result=[0,0,0]),
)
token = os.environ["CONFIG.nintendo_wifi_connection.pokemon_plaza.internal_token"]
response = requests.post(
    "http://127.0.0.1:8092/internal/pkmn-plaza/runtime-state",
    headers={"Authorization": "Bearer " + token}, json=state, timeout=5,
    allow_redirects=False,
)
assert response.status_code == 204
```

Question text supports the reference Gen IV Latin alphabet, digits and
limited punctuation. Live minigames and lobby population are outside these
routes.

## Validation

The endpoint recognizes Random Matchup and GTS requests. It checks the
220-byte Gen V party records, including checksums, block order, species,
forms, items, moves, abilities and EV totals. The token field is parsed
as UTF-8. It does not establish a player identity. The reply includes a
party flag, one status word per record and a 128-byte tail. Set
`CONFIG.nintendo_wifi_connection.pokemon_validation.response_tail_hex` to 256 hex digits to override the
default zero tail. The legacy alias `CONFIG.nintendo_wifi_connection.pokemon_validation.signature_hex` must
agree if both are set. This is structural validation only. Battle Subway
and unknown request types are rejected.

## Game Sync

Configure `CONFIG.nintendo_wifi_connection.pokemon_game_sync.basic_auth_header` with the complete Basic
header value expected by the client. Keep the endpoint behind TLS. A trusted
service must supply a separate time-limited session for each authenticated
owner. The existing Frontend prepares a fresh token with `session_token()` in the Game Sync wire adapter. The trusted service registers that value and calls `backends.protocols.nintendo_wifi_connection.pokemon_game_sync.issue_session(db, owner_id, token,
ttl=300)` within a SQLAlchemy transaction and delivers the returned token
privately after commit. The database stores the SHA-256 digest. There is no
public issuance route or automatic NAS-to-Game-Sync session exchange.
Avoid recording query strings in access logs.

Clients supply `tok`, `gsid`, `p` and optionally `rom`, `langcode` and
`dreamw`. Game Sync supports account creation, play status, save upload,
download and wake confirmation, memory link and the sleepy species list.
An operator can set `download_payload`, `memory_link_payload` and the
128-byte `sleepy_bitlist` on the corresponding `dwc.pkmn_gamesync_players`
row. An absent list returns HTTP 503 unless a fallback is configured.

| Lowercase field in `CONFIG.dwc.pkmn_gamesync` | Default | Effect |
| --- | --- | --- |
| CLEAR_DOWNLOAD_PAYLOAD_ON_WAKE | true | Clear pending downloads when the client confirms waking |
| ALLOW_OVERWRITE_UPLOADED_SAVE | false | Permit replacement while sleeping |
| ALLOW_PLAYER_VERSION_MISMATCH | false | Permit ROM or language changes |
| SLEEPY_BITLIST_HEX | unset | Fallback list as 256 hex digits |
| WORLDBATTLE_MODE | maintenance | Return HTTP 502 for maintenance or 503 for high-traffic |

World Battle service, Dream World scheduling and full save-file validation
are unavailable. Uploaded saves remain opaque and owner-specific.
