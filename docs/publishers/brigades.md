# GameSpy Brigades

Install `common/migrations/publishers.sql` after the GameSpy schema. The HTTP listener uses `gamespy.json → options.brigades.bind`. A GET on `/BrigadesService.svc` returns `GameSpy Brigades endpoint`. POST SOAP requests to that path using namespace `http://gamespy.net/brigades/2008/08`.

## Identity

Supply the SDK's `Request/LoginCertificate` and hex `Request/Proof`, or send the game-bound `SessionToken` from the existing web login. Supplying both requires the same authenticated profile. The verifier uses `gamespy.json → options.auth.public_key` pointing to a PEM public key or falls back to the private PEM at `gamespy.json → options.auth.key`. Use the corresponding signing key on the web login frontend.

Web login now puts a fresh nonce and a SHA-256 commitment to the SDK proof in the signed 128-byte server-data field. The SDK derives its proof from the peer private exponent. Old certificates with constant server data require a fresh login. The verifier checks signature, expiry, proof, enabled account, profile ownership and title permissions. This legacy wire format uses RSA/MD5. Keep credentials and proofs off logs.

## Supported operations

The service parses the 27 reference actions. It supports creation, edits, disbanding, recruitment, pending invitations, join requests, role assignment, role entitlements, transferring leadership, search, history, member profile refresh and local messaging. Membership operations run in a game-scoped transaction. The authenticated profile becomes the initial creator and leader, independent of the IDs supplied by the client.

- The default configuration allows 64 occupied slots per brigade and one active or pending membership per game. Leader and Member are protected roles. The eight standard entitlements are available. Search responses are capped at 512 records.
- The optional internal match feed accepts JSON via POST to `/internal/brigades/matches` with a bearer token matching `gamespy.json → options.brigades.internal_token`. Leave the variable unset to disable the route. Required fields are `brigade_id`, `match_id`, `instigating_profile_id`, `access_level`, `action` and `notes`. Optional fields are `target_profile_id`, `source_profile_nickname` and `target_profile_nickname`. Include the appropriate audience bits in `access_level` for leader (2), active member (4) or public (8) visibility.
- Messages stay in `gamespy.brigades_messages` for local processing. There is no external SMTP delivery or email cache. The profile refresh updates the stored nickname. Custom per-game role catalogs and administrator overrides are unavailable. Logo updates receive the same unsupported-operation result as the reference service.

Run `unittest.json → options.test.postgres=1 python -m unittest tests.integration.gamespy.brigades.publisher_brigades_tests` with the disposable CI database and a synthetic game record. Tests exercise generated SDK login responses, proof tampering, actor and membership checks, delegation, history visibility and internal writes.
