# C&C Online, Mangler and MatchBot

Apply the EA schema migration once. To enable only these listeners, set `CONFIG.electronic_arts.electronic_arts.services=CNCOnline,CNCLadder,CNCMangler` and run `python -m frontends.electronic_arts.server_launcher` with `src` on the Python path. Each listener is independently selectable.

| Listener | Frontend setting | Purpose |
| --- | --- | --- |
| CNCOnline | `electronic_arts.json → servers.CNCOnline` | HTTP GET and HEAD, default port 8100 |
| CNCLadder | `electronic_arts.json → servers.CNCLadder` | One TCP report per connection, default port 4325 |
| CNCMangler | `electronic_arts.json → servers.CNCMangler` | Comma-separated assigned IPv4 addresses with base ports, default 127.0.0.1:4321 |

Each Mangler bind reserves four adjacent UDP ports. The base port accepts 20-byte datagrams. A valid normal request returns one observed address, while a blitz request returns up to four replies from the corresponding offsets to the original IP and consecutive client ports. Use different assigned IPv4 addresses for a multi-address deployment.

## Public content and reports

Populate `ea.cnc_content(path, body, last_modified)` with public assets only. Paths are case-sensitive, relative to the content root. The backend reads a single row per request, so publishing takes effect after commit. Each row needs a valid HTTP date and at most 1 MiB of binary content. Missing resources return 404. Invalid published data returns 503.

- `servserv/generals/*.txt` and `servserv/GeneralsZH/*.txt` support a single filename component.
- `u/f/eagames/redalert3/patches/livesite/config.txt` serves the RA3 configuration. Every config.txt must contain at least 100 bytes and end with LF.
- `ccgenerals/display.html` and `ccgenzh/display.html` are public pages.
- `/software/launch/arcadecount2.dll?svcname=ccgenzh` reads `ccgenzh/count.txt`. The same mapping applies for ccgenerals. The last backslash-delimited field must be a nonnegative 32-bit count.

Set `CONFIG.electronic_arts.command_and_conquer_online.ladder_game` on the backend to `ccgenerals` or `ccgenzh` for the ladder listener. Reports carry no trustworthy title identifier. Close the write half of the TCP connection after the final size field. The backend validates the declared size and per-player statistics, then preserves the original bytes, source IP and receipt time in `ea.cnc_ladder_reports`. Treat this private table as unverified player reports. Scores and ratings remain unchanged.

## MatchBot

Run `python -m frontends.electronic_arts.matchbot` as a separate process for each quickmatch room. Set these fields in lowercase under `CONFIG.ea.cnc_matchbot`.

| Suffix | Value |
| --- | --- |
| GAME | `ccgenerals`, `ccgenzh` or `redalert3pc` |
| NICK, PROFILEID | A dedicated bot nickname up to 20 characters and positive SDK profile ID |
| GROUPID | Positive room ID for Generals or Zero Hour. RA3 uses `#GSP!redalert3pc` |
| SECRET_KEY, CDKEY | PeerChat game secret and authorized CD key. Supply privately at runtime |
| PEERCHAT | Host and port, default 127.0.0.1:6667 |

The bot negotiates CRYPT, registers, joins and waits for the end of the names list. Only channel members can queue through a direct PRIVMSG. Generals and Zero Hour support groups of 2, 4, 6 and 8 players. Widening relaxes score, latency and disconnect checks while preserving map and game compatibility. RA3 supports experimental solo 1v1 only. Its stats field order still needs original-client verification. Broadcasting and premade teams are disabled. Disconnecting discards the queue. The bot retries after five seconds.

The PeerChat backend resolves a direct message to a registered server and TCP endpoint. The recipient frontend checks the current nickname and serializes channel and direct replies through the connection's stream cipher.

Run `python -m unittest frontends.tests.electronic_arts.command_and_conquer.ea_cnc_tests tests.integration.electronic_arts.command_and_conquer.ea_cnc_tests frontends.tests.gamespy.chat.chat_directory_tests tests.integration.gamespy.chat.chat_directory_tests`. Use the disposable CI PostgreSQL setup for storage and chat integration cases.
