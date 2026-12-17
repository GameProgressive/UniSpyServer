# BFMC and account recovery

The Python gateway exposes `BFMC` on HTTP port 8084 and `AccountWeb` on HTTP port 8101. Existing UniSpy databases need `common/migrations/publishers.sql` once. New installations include it in `common/init.sql`. Keep legacy HTTP listeners on trusted networks. Disable query-string logging because BFMC clients pass GPCM tickets in URLs.

## BFMC

The endpoints accept GET and POST. Both methods read the query string. Replies are plain text with CRLF separators.

| Endpoint | Behavior |
| --- | --- |
| `/BFMC/Stats/getplayerinfo.aspx` | `pid` selects one 27-field player record |
| `/BFMC/Stats/stats.aspx` | `sort` selects rank, score, pph, kills, ratio or vehicles. Optional `k_filter` and `v_filter` select kits and vehicles |
| `/BFMC/Clans/leaderboard.aspx` | Returns seven clans beginning at `startrank` when `endrank` is present, or a window around `clanid` |
| `/BFMC/Clans/claninfo.aspx`, `clanmembers.aspx` | Clan details and ranked membership |
| `/BFMC/Clans/createclan.aspx`, `updateclan.aspx`, `disband.aspx` | Create a clan, edit its details, or dissolve it |
| `/BFMC/Clans/addmember.aspx`, `deletemember.aspx`, `changerank.aspx` | Change membership or transfer leadership using `profileid` and `rank` |
| `/BFMC/Clans/clanmessage.aspx` | Notify other members using `message` |

Populate `gamespy.bfmc_player_stats` with game statistics. A missing row gives a new player's rank of 1 and zero for all other fields. Rankings use unique nicknames from the configured namespace. Set `gamespy.json → options.bfmc.namespace_id` to match the GPCM subprofiles, default 0. An empty player list selects the first ten, one `pid` selects a window around that player, and a comma-separated list ranks just those profiles.

All writes require an active GPCM `authtoken` and a matching subprofile. Partner title checks use `gamespy.json → options.bfmc.gamename`, default `bf2mc`. Rank 0 leads the clan, rank 1 may recruit and rank 2 is a member. A leader must transfer leadership or disband before leaving. Players already assigned to another clan must leave it before joining. This prevents one clan from removing another clan's members without permission.

To enable live notifications set `gamespy.json → options.bfmc.notifications=1` on the backend and the GameSpy frontend running PresenceConnectionManager. Both processes need the same `private/gamespy_pcm.json → options.bfmc.signing_key`. The frontend connects to an authenticated internal WebSocket. The backend publishes signed updates through PostgreSQL after the clan transaction commits. Only verified online profiles in the right namespace receive packets. Block lists apply in both directions. Notifications are best effort with no offline replay.

## Account Web

`/lostpassword.aspx` accepts a form POST using the original `_ctl0:PageBody:_ctl0:emailTextBox` field. `/support/reqemail.asp` also accepts the legacy GET `email` parameter. HEAD never queues a request. The legacy GET uses distinct responses for unknown and known addresses, so limit its exposure.

Valid requests for active local users create a row in `gamespy.account_web_queue` with a request id, user id and timestamp. Operators can review this queue for a separate recovery workflow. No password enters the queue. No SMTP client runs and these routes never change passwords. A recipient cooldown and an IP request limit protect queue admission. Set `gamespy.json → options.account_web.reminder_cooldown_secs` (default 300) and `gamespy.json → options.account_web.max_requests_per_sec_per_ip` (default 1, or 0 to disable the IP limit).

The built-in recovery form and local CSS contain no external tracking code. Optional HTML, CSS or JavaScript can be supplied in `gamespy.account_web_pages`. The four accepted path keys are listed in the migration, with a 1 MiB limit per asset.
