# WiiConnect24 and Mario Kart Wii

Run the common DWC migration. Select the two HTTP listeners with
the following fields in `common/config/nintendo_wifi_connection.json` on the frontend.

~~~sh
# CONFIG.nintendo_wifi_connection.nintendo_wifi_connection.services = WiiConnect24,MKWRace
# nintendo_wifi_connection.json → servers.WiiConnect24 = 127.0.0.1:8097
# nintendo_wifi_connection.json → servers.MKWRace = 127.0.0.1:8086
~~~

Use an isolated network for old clients. The console protocols carry credentials
and player identifiers. Restrict administrative routes to operators and use
TLS for operator requests. Each service checks its own bearer token. An unset
operator token disables its routes. The server ships without course archives or notification assets.

## WiiConnect24

Set a persistent random **CONFIG.nintendo_wifi_connection.wii_connect_24.hash_key** on the backend before
registering consoles. Losing or changing this key invalidates stored mail
credentials. Without it the mail endpoints return 503. The variable
CONFIG.nintendo_wifi_connection.wii_connect_24.mail_interval_minutes defaults to 10.

The console posts to account.cgi, check.cgi, send.cgi, receive.cgi and
delete.cgi under /cgi-bin/. Registration returns a random password and mail
check ID once. The database stores their keyed digests. Public mail requires
the authenticated Wii sender address. Delivery stays within registered Wii
accounts, up to eight recipients per message and sixteen messages per request.
The mailbox replays unacknowledged messages before delivering a new batch.
Deletion only removes messages previously returned to that recipient.

Set CONFIG.nintendo_wifi_connection.wii_connect_24.internal_token on the backend to use these paths under
/internal/wiiconnect24/ with Authorization set to Bearer followed by the token.

| Path | Method | Fields |
| --- | --- | --- |
| accounts | GET | Optional after_mlid and limit query parameters |
| mail | POST | sender_mlid, recipient_mlid and body_base64 containing an RFC 822 message |
| download-content | POST | key, optional content_type and body_base64 up to 500 KiB decoded |
| download-content | DELETE | key |
| download-tasks | POST | task_id, content_key, optional owner_mlid, app_id and schedule settings |
| download-tasks | GET | Optional owner_mlid, app_id and include_disabled filters |
| download-tasks | DELETE | task_id |

Writes consume JSON. The task list stores operator scheduling metadata.
Clients pull published bytes from /download/{key} or /content/{key} with
ETag or Last-Modified validators. Removing content also removes its tasks.

## Mario Kart Wii RaceService

POST SOAP to /RaceService/NintendoRacingService.asmx. GetRegionalData defaults
to Worldwide. GetContestData reads operator-supplied text and ghosts.
SubmitScores checks each 80-byte player record including the stored Mii CRC,
appearance and controller ID before writing the batch. Only improved times
replace a record. SubmitGhost attaches a file ID to an existing matching
time. Upload the actual ghost file through SAKE. A better time clears the
old reference. GetTopTenRankings, GetTenAboveRankings and GetFriendRankings
preserve rank positions. The latter reads the local GameSpy friend list.
As in the reference implementation the console supplies its profile ID.
Run this service on a trusted game network.

Set CONFIG.nintendo_wifi_connection.mario_kart_wii_race.internal_token on the backend. POST JSON to the following
paths under /internal/mkw-race/ with a bearer token. Use game_id 1687 for
the default download service or set CONFIG.nintendo_wifi_connection.mario_kart_wii_race.download_game_id.

| Path | Required fields in addition to game_id |
| --- | --- |
| regions | region_id, region_name |
| contests | region_id, course_id, contest_message, special_message, ghosts with profile_id, course_id, level and raw_data_hex |
| competitions | competition_id (1–49), rkc_payload_base64, rkc_source |
| competition-localizations | competition_id, region, language, title, wii_description, text_source |
| active-competition | competition_id, region, language, race_service_course_id (32–65535), event_id |
| active-competition/rotate | region, language, race_service_course_id, event_id and optional after_competition_id |
| track-rankings | region, language and payload_base64 encoding 33 pairs of 224-byte records |
| special-ghosts | region, language and entries_base64 with up to ten 132-byte entries |
| download-artifacts | file_name, payload_base64 and optional content_type. DELETE takes game_id and file_name |
| wc24-mail | from_mlid, to_mlid, date, message_id and mail. This builder does not need game_id |

Publish a trusted competition archive, then its translation, then activate it.
Use integer Unix seconds for active_from and active_until. Rotation also
accepts duration_seconds instead of an end time. Assign each occurrence a
distinct event_id. Scores for scoremode 1 use the active upload course and
honor the RKC time limit. Competition reads also accept the stock event ID
plus 63. Closed events remain readable until rotation.

GET /raceservice/maindl_eu_en.ashx generates a current Distmap from the active
European English catalog. Replace eu and en to select another locale.
Static maindl files cannot override the active competition. The corresponding
messagedl_eu_en.ashx serves published channel notifications. Only publish
trusted files. The notification parser checks the MIME envelope and attachment
type but does not audit every embedded texture or channel-jump resource.

The wc24-mail builder supports challenge, challenge_script, records, inv_reply
and visible_invite in mail.kind. Its JSON result can be submitted to the
WiiConnect24 mail route. Building a message alone never queues it.

Run the backend tests in a disposable CI database with CONFIG.unittest.test.postgres=1.

~~~sh
python -m unittest tests.integration.nintendo_wifi_connection.wii_connect_24.dwc_wc24_tests tests.integration.nintendo_wifi_connection.mario_kart_wii.dwc_mkw_tests
~~~
