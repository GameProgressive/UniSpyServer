# GameSpy service setup

Python 3.12 frontends handle GameSpy packets and SOAP. They send typed requests
to the FastAPI backend. The backend owns PostgreSQL transactions, game rules
and LISTEN/NOTIFY notifications. Keep the backend on the trusted service network.

## Database upgrade

Follow the [database upgrade guide](database-migrations.md). The migrator
recognizes the original GameSpy schema, the split schema and the partner
registry. Existing accounts and registrations are retained.

## GameSpy clients

- GPSP uses one PMatch route. PeerChat supports LIST, LISTLIMIT and KICK,
  including notifications to other frontends. Chat processes must share PostgreSQL.
- GCDKey listens on UDP 29910. Existing CDKey configuration is recognized.
  Provision issued keys privately in `gamespy.gcd_keys` with the SDK product ID
  and the original CD key. The challenge calculation requires the original
  value. Restrict access to that table and backups. Product ID -1 explicitly
  shares a key across products. Unregistered or disabled keys are rejected.
  Active leases, duplicate challenges and disconnects use `gcd_key_sessions`.

## PeerChat and presence

PeerChat checks the room key, ban masks, invitation and capacity on JOIN.
Each connection may join up to 64 rooms. Invitations are consumed on entry.
A channel operator can set the group name with SETGROUP.

Only the frontend translates IRC signs and letters. The internal mode
command contains a channel name and an ordered list of changes. An empty
list reads the policy. Each change contains an operation (add or remove),
a semantic mode and, when required, a typed value. A failed change rolls
back the whole request. The GameSpy and MLS adapters use the same admission
policy while keeping protocol-specific directories and identities.

To enable OPER, set `options.chat.operator_ids` in the backend JSON to a
comma-separated list of trusted GameSpy profile IDs. The default is empty.
OPER checks the namespace-zero unique nickname, email and stored credential.
All listed operators have KILL and policy administration rights. Keep the
control network private. KILL uses the existing broker for remote clients.

SETCHANPROPS and SETUSERMODE rules are in memory in one backend process.
Use one backend worker for these commands. Restarting it clears the rules.
LISTCHANPROPS and LISTUSERMODES accept a channel mask. DELCHANPROPS and
DELUSERMODE accept the record ID. Room key, limit and invite overrides apply
when joining. The directory reflects visibility, group, topic and capacity.
User masks support hostmask and profileid with b, I, v, o and O on entry.
Deleting a rule affects subsequent joins. Existing members keep their roles.

GPCM quiet flags apply to the current session. Revoke removes the reverse
friend edge. Delprofile removes the active profile from its authenticated
namespace, preserves the shared account and other namespaces, and refuses
to remove the last profile in that namespace.

## SAKE

The SOAP storage service accepts a live GP login ticket plus the title secret,
or a game-bound WebServices SessionToken. Records default to owner-only access
and no per-owner count limit. Use `gamespy.sake_table_policies` for public reads,
write permissions, ratings and per-owner limits. The random lookup returns one
record. Ratings are unique per profile and record. Dynamic fields and the
existing filter language remain in use.

The WebServices listener accepts POST to `/SakeFileServer/Upload.aspx` and
`/SakeFileServer/UploadStream.aspx` and GET to `/SakeFileServer/Download.aspx`.
Supply gameid and pid, plus fileid for a download. Files use generated IDs.
Files in the same game are shared, independently of record permissions.

| JSON field | Where to set | Default |
| --- | --- | --- |
| gamespy.json → options.sake.file_max_upload_bytes | Frontend and backend | 33554432 |
| gamespy.json → options.sake.file_owner_quota_bytes | Backend, per game and owner | 268435456 |
| gamespy.json → options.sake.file_require_session | Backend | 0 |

Legacy SDK file requests identify a profile by pid alone. Anyone knowing a
valid profile ID can claim that identity in this mode. For clients able to send
a SessionToken header, set gamespy.json → options.sake.file_require_session=1 to enforce it.
A supplied token must always match the game and profile. File retention is
operator-managed.

## ATLAS

Use the existing SessionToken flow with CreateSession, SetReportIntention and
SubmitReportData. Supply a hex-encoded SC v2 snapshot. Only the authoritative
host report scores a match. The backend records game, player and team results
and updates player Elo for eligible results. The Red Alert 3 PC version 5
rules also support Ranked_1v1 and Ranked_2v2.

The SOAP endpoint `/ATLAS/DataService/2.0/StatisticsService.svc` accepts
GetGameStats, GetPlayerStats and GetTeamStats. Omit queryid for Overall or
register a title-specific query UUID with its scope, category, version and
game ID in `gamespy.atlas_stat_queries`. Unregistered UUIDs are rejected.
Certificate/DIME submission and custom XML scoring rules are outside this API.

## GameStats and Statsmaster

The game must be enabled in the game catalog and know its title secret.
GameStats verifies each participant before scoring final reports. The SDK
computes its proof from a player secret and the match challenge. By default
the server uses the stored account value. A GP password digest cannot verify
a proof built from the original cleartext password.

For independent GameStats credentials, set `backend.json → options.gamestats.keys_file` on
all backend workers and the management process. Use a private JSON object
mapping decimal profile IDs to dedicated secret strings. Give clients the
matching GameStats secret. Do not store GP passwords in this file. When set,
profiles without a key fail verification. Restart workers after rotation.
Historical verification results are retained across rebuilds.

Built-in Python rules are bound to st_highscore, st_rank, thugpc and thug2pc.
The last two use the thug and thug2 packages. Read statistics on the WebServices
port at `/<game>/<page>` or `/games/<game>/web/<page>`. Example requests include
`/st_highscore/playertimes.asp?pid=20`, `/st_rank/playerratings.asp?pid=20`
and `/thugpc/ratings.txt`. THUG titles also expose public read-only getpd data.

Use the JSON files in common/config/. Preview recomputes results
inside a rolled-back transaction. Pause retains incoming reports. Resume
rebuilds and enables scoring. Publish binds a built-in package and pauses it.
Use exclude or restore with --report and a snapshot ID to correct a result.

```sh
export PYTHONPATH="$PWD/src"
python -m backends.protocols.gamespy.game_status.manage st_rank preview --page playerratings.asp --pid 20
python -m backends.protocols.gamespy.game_status.manage st_rank rebuild
```

See [CI](ci-cd.md) for the isolated PostgreSQL and SDK test commands.
