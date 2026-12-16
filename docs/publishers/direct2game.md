# GameSpy Direct2Game

The Python listener accepts SOAP 1.1 requests on HTTP port 8083. Use
`frontend.json → options.publishers.services=Direct2Game` to select it and
`gamespy.json → options.direct2game.bind` to change its address. Configure a shared
`shared.json → options.gateway.rpc_token` for the frontend and backend. Apply the publisher
migration once before serving requests. Keep the backend private. Use TLS
for traffic carrying certificate proofs, activation data or download headers.

| Path | Public operations | Operations requiring a certificate and proof |
| --- | --- | --- |
| /catalogservice.svc | GetAllItems, GetItemsByCategory, GetItemDetails, GetStoreAvailability, GetStoreExtensionData | GetDownloadInfo, GetItemActivationData, CheckForContentUpdates |
| /accountservice.svc | None | GetUserCreditCards |
| /purchaseservice.svc | None | GetOrderTotal, PlaceOrder, GetPlacedOrder, GetPurchaseHistory |

GET on any of these paths returns `GameSpy Direct2Game endpoint`. POST accepts
a SOAP envelope or a bare operation containing a single request element.
A supplied SOAPAction must match the operation. The request limit is 2 MiB.
The XML namespace is `http://gamespy.net/commerce/2009/02`.

## Setup

Set `gamespy.json → options.auth.public_key` on the backend to the path of the GameSpy login
service's PEM public key. The shared verifier can also load a private PEM via
`gamespy.json → options.auth.key`. Protected calls require a live signed SDK certificate and
its proof, an active local profile and access to the requested GameSpy title.
The order lookup uses the game recorded on the order. No profile identifier
from a standalone XML field selects the customer.

The catalog starts empty. The backend reads the tables in
[direct2game.sql](../../common/migrations/publishers/direct2game.sql).
The following example adds a free test item to an isolated database where
GameSpy game 1 is enabled.

```sql
BEGIN;
INSERT INTO gamespy.direct2game_stores(game_id,version,region)
VALUES (1,1,'eu');
INSERT INTO gamespy.direct2game_items
    (game_id,version,region,item_id,name,culture_code,currency_code,categories)
VALUES (1,1,'eu',7,'Demo','en','EUR',ARRAY['Sample']);
COMMIT;
```

The store scope includes game ID, version, region and access token. A missing
store reports status 100. Status 10 enables the free account 2147483647.
The following public probe lists the example item.

```sh
curl -sS http://127.0.0.1:8083/catalogservice.svc \
  -H 'Content-Type: text/xml' -H 'SOAPAction: GetAllItems' \
  --data '<GetAllItems><request><gameid>1</gameid><version>1</version><region>eu</region></request></GetAllItems>'
```

## Order and ownership rules

1. GetOrderTotal prices each item from the catalog in integer cents, validates
   the selected account and returns a root order ID. Submit unique items with
   positive quantities. Every quote contains at most 256 lines.
2. PlaceOrder matches the quote, game, profile, exact ordered lines and amounts.
   Unplaced quotes expire after 30 minutes. Repeated requests for the same
   order return its stored receipt. If a client omits rootorderid, an identical
   successful or pending receipt takes precedence over a new quote.
3. The backend rechecks current item data and entitlement quantities before
   attaching licenses. A single denied item prevents delivery of the entire
   order. GetPlacedOrder refreshes pending orders. GetPurchaseHistory checks
   the profile, game and store token.
4. A successful receipt establishes ownership. GetDownloadInfo and
   CheckForContentUpdates use the current download rows. GetItemActivationData
   additionally requires an enabled, explicitly provisioned activation code.

No payment gateway is connected. GetUserCreditCards returns local account
labels with placeholder zero digits. Never store payment credentials.
The operator may supply the following rows in the `gamespy` schema.

| Table | Provisioning |
| --- | --- |
| direct2game_accounts | Profile, game, local account label and status. Codes 1, 60, 61 and 63 mean ready, failed, pending and insufficient funds. |
| direct2game_entitlements | Per-profile quantities and optional licenses, included item IDs and activation code. Licenses map a name to an operator-issued value. |
| direct2game_downloads | File ID, URL, optional request headers, sequence, version and requirement level OPTIONAL, MANDATORY or FORCED. |

Items with a price or tax require an explicit entitlement. Included items in
an authorized bundle must exist in the same game. The service rejects cycles,
duplicate children and bundles over 16 levels or 1,024 items. It does not
generate license keys, activation codes or external download credentials.

## Testing

Run the synthetic signer, store and fulfillment tests against an isolated
database prepared with the migrations.

```sh
# backend.json → options.test.postgres = 1
PYTHONPATH=src python -m unittest tests.integration.gamespy.direct2game.publisher_direct2game_tests
```
