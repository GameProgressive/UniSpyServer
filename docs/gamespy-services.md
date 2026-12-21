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
- CDKey listens on UDP 29910.
  Provision issued keys privately in `gamespy.gcd_keys` with the SDK product ID
  and the frontend-prepared key hash. Keep the original CD key on the player
  device for challenge verification. Protect historical keys and backups. Product ID -1 explicitly
  shares a key across products. Unregistered or disabled keys are rejected.
  Active leases, duplicate challenges and disconnects use `gcd_key_sessions`.

## Query Report and Server Browser

Set `CONFIG.gamespy.qr.query_probe` to true to check the UDP return
path before forwarding QR1 status reports or QR2 heartbeats and keepalives.
This is off by default. Only the observed public IPv4 sender is checked.
Private and loopback servers keep their existing behavior. The check uses
a random QR1 echo or a QR2 challenge and query, with a 750 ms deadline and
32 concurrent checks per process. Failed checks do not refresh the listing.
Servers expire after 180 seconds without a refresh.

Server Browser V2 clients requesting flag 0x04 receive the push-key table
and encrypted updates. Every three seconds the frontend refreshes subscribed
lists through the normal backend query. The same filter and limit apply on
each refresh. Supported predicates include comparisons, LIKE, bit masks,
parentheses and AND/OR. A new list request replaces the previous subscription.
To derive country and GameSpy region from IP addresses, set
`CONFIG.gamespy.server_browser.geoip_database` to a local MaxMind country database
path on the backend. With the default null value, reported fields are retained.

## Provider login compatibility

LoginPs3Cert, LoginPs3CertWithGameId and LoginFacebook return SOAP error 7.
No external provider verification is configured. These calls never create
a session, issue certificates or forward provider tickets to the backend.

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

To enable GameSpy OPER, set `CONFIG.gamespy.chat.operator_ids` to a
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

GPCM delivers buddy requests, approvals and presence changes to local clients
by default. For multiple GPCM frontends, set the same private value in
`common/credentials/gamespy_pcm/gpcm.signing_key` on the backend and PCM frontend.
Use at least 32 random printable ASCII characters without spaces. Leave the
key null for a single frontend. With a key configured, the backend publishes
events in the current PostgreSQL transaction. Frontends subscribe through
`/GameSpy/PresenceConnectionManager/presence` on the private backend network.
Pending requests are replayed on login until accepted or blocked. Ordinary
buddy messages remain local to a frontend and return GP error 0x903 when
the recipient is offline.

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
| CONFIG.gamespy.sake.file_max_upload_bytes | Frontend and backend | 33554432 |
| CONFIG.gamespy.sake.file_owner_quota_bytes | Backend, per game and owner | 268435456 |
| CONFIG.gamespy.sake.file_require_session | Backend | 0 |

Legacy SDK file requests identify a profile by pid alone. Anyone knowing a
valid profile ID can claim that identity in this mode. For clients able to send
a SessionToken header, set CONFIG.gamespy.sake.file_require_session=1 to enforce it.
A supplied token must always match the game and profile. File retention is
operator-managed.

## ATLAS

Use the existing SessionToken flow with CreateSession, SetReportIntention and
SubmitReportData. Supply a hex-encoded SC v2 snapshot. Only the authoritative
host report scores a match. The backend records game, player and team results
and updates player Elo for eligible results. The Red Alert 3 PC version 5
rules also support Ranked_1v1 and Ranked_2v2.

To enable free-for-all Elo for a dedicated report version, set
`CONFIG.gamespy.atlas.ffa_place_keys` to a space-separated string
of `gameID:version:keyID` entries. For example, `"15:7:23"` selects player
string key 23 (ARENA_FFA_PLACE) for game 15 version 7. Leave it null to
preserve existing scoring. The built-in Red Alert 3 PC version 5 rules take
precedence. Use a separate version for duels or team play.

FFA reports require 3 to 256 players with team ID zero and no team section.
Use competition ranks such as `1`, `2t2`, `2t2`, `4` for two players tied for
second. Each player's Overall Elo change averages the pairwise differences
between actual and expected scores with K = 32 and scale = 400. Invalid
placements roll back the submission.

The SOAP endpoint `/ATLAS/DataService/2.0/StatisticsService.svc` accepts
GetGameStats, GetPlayerStats and GetTeamStats. Omit queryid for Overall or
register a title-specific query UUID with its scope, category, version and
game ID in `gamespy.atlas_stat_queries`. Unregistered UUIDs are rejected.
CompetitionService also accepts a login certificate and proof on CreateSession
and SetReportIntention. SubmitReport uses an unchunked application/dime message
with the SOAP envelope (cid:id0) followed by the binary SDK report (report).
The player frontend verifies the certificate with the configured Auth public key. The backend checks the profile, account and title binding.
StatisticsService accepts authcertificate and authproof in the request.
Do not send credentials over an untrusted connection.

The frontend parses SOAP and DIME before forwarding JSON. The original HTTP
body is empty in the internal request. SubmissionHandler returns structured
action, competition and body fields. Deploy both sides together so that the
frontend can render the corresponding XML response.

### ATLAS scoring configuration

Set `CONFIG.gamespy.atlas.rules_directory` to a backend directory.
Each file is named `<gameID>-<version>.xml`, for example `15-7.xml`.
Missing files use built-in rules. Invalid files reject the submission.
A file overrides the default Elo and FFA policy for its game and version.
Keep the same files on all backend workers. Use a new version to change
the meaning of stored counters. Existing matches are not recalculated.

This example uses K = 64 for the first ten matches per player and 24 later.

```xml
<Atlas>
  <Ruleset xmlSchemaVersion="3" version="7">
    <Category id="1" name="Overall"/>
    <Stat id="1" categoryId="1" scope="Player" type="int" name="ELO" defaultValue="1000"/>
    <Stat id="2" scope="Static" type="int" name="ELO_K_FACTOR" defaultValue="24"/>
    <Stat id="3" scope="Static" type="int" name="ELO_SCALE" defaultValue="400"/>
    <Stat id="4" scope="Static" type="int" name="ELO_PROVISIONAL_K_FACTOR" defaultValue="64"/>
    <Stat id="5" scope="Static" type="int" name="ARENA_PROVISIONAL_STATUS" defaultValue="10"/>
    <Rule id="1" operation="StandardELO" statId="1">
      <InputStat statId="1"/>
      <InputStat statId="2"/>
      <InputStat statId="3"/>
      <InputStat statId="4"/>
      <InputStat statId="5"/>
      <OutputStat statId="1"/>
    </Rule>
  </Ruleset>
</Atlas>
```

The supported categories are Overall, Ranked_1v1 and Ranked_2v2. Each accepts
one StandardELO rule. ELO_TEAM_SIZE, ELO_TEAM_SOURCE (Report or Results),
ELO_QUALIFIER_SCOPE (Player or Game), byte qualifier keys and ARENA_FFA_PLACE
can be supplied as additional inputs. The provisional count uses the previous
GAMES value in that category.

Integer rules can override GAMES, WINS, LOSSES, DRAWS, DISCONNECTS and DESYNCS
using InputKey, InputConstant or InputStat. Supported operations include
Replace, Add, Subtract, Multiply, Divide, Ratio, Minimum, Maximum, Increment,
result-specific increments and win/loss/tie streaks. Division truncates toward
zero. Missing keys and zero divisors leave the previous value unchanged.
Custom floating-point fields and external Arena ladder updates are unsupported.

## GameStats and Statsmaster

The game must be enabled in the game catalog and know its title secret.
GameStats verifies each participant before scoring final reports. The SDK
computes its proof from a player secret and the match challenge. By default
the frontend uses its local `gamestats` entry for the profile and the backend compares the prepared candidate with the stored account value. A GP password digest cannot verify
a proof built from the original cleartext password.

For independent GameStats credentials, set `common/credentials/gamespy/gamestats.keys_file` on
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
