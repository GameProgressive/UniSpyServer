import unittest
from xml.etree import ElementTree as ET

from core.contracts.gateway import Request
from frontends.nintendo_wifi_connection.protocols.mario_kart_wii.contracts.requests import (
    MKWRaceRequest,
)
from frontends.nintendo_wifi_connection.protocols.mario_kart_wii.contracts.responses import (
    MKWRaceResponse,
)
from frontends.nintendo_wifi_connection.protocols.mario_kart_wii.contracts.results import (
    MKWRaceResult,
)
from frontends.gamespy.protocols.brigades.contracts.requests import BrigadesRequest
from frontends.gamespy.protocols.direct2game.contracts.requests import (
    Direct2GameRequest,
)


class SoapTests(unittest.TestCase):
    def parse(self, model, name, body):
        xml = f'<s:Envelope xmlns:s="urn:test"><s:Body><{name}>{body}</{name}></s:Body></s:Envelope>'
        fields = Request(method="POST", path="/", body=xml.encode()).model_dump(
            mode="json", exclude_unset=True
        )
        data = model.gs_parse(fields)
        self.assertEqual(data.body, b"")
        self.assertNotIn("nodes", data.model_dump_json())
        self.assertNotIn("Envelope", data.model_dump_json())
        self.assertNotIn("command", data.model_dump())
        self.assertEqual(data.command_name, name)
        return data

    def test_catalog(self):
        c = self.parse(
            Direct2GameRequest,
            "GetItemDetails",
            "<request><gameid>7</gameid><itemid>42</itemid><version>1</version></request>",
        )
        self.assertEqual((c.game_id, c.item_id, c.version), (7, 42, 1))

    def test_brigades(self):
        c = self.parse(
            BrigadesRequest,
            "RoleUpdate",
            "<Request><GameID>7</GameID><EntitlementIDs>2</EntitlementIDs><EntitlementIDs>8</EntitlementIDs></Request>",
        )
        self.assertEqual(c.game_id, 7)
        self.assertEqual(c.fields.entitlement_ids, [2, 8])

    def test_duplicate_id(self):
        c = self.parse(
            BrigadesRequest,
            "BrigadeSearch",
            "<Request><GameID>7</GameID><GameID>8</GameID></Request>",
        )
        self.assertTrue(c.malformed)

    def test_regions(self):
        c = self.parse(MKWRaceRequest, "GetRegionalData", "<gameid>12</gameid>")
        self.assertEqual(c.game_id, 12)
        data = MKWRaceResult.model_validate(
            {
                "command_name": c.command_name,
                "regions": [{"regionid": 1, "regionname": "A&B"}],
            }
        )
        self.assertEqual(data.body, b"")
        response = MKWRaceResponse(data)
        response.build()
        self.assertEqual(
            ET.fromstring(response.sending_buffer.body).findtext(".//{*}regionname"),
            "A&B",
        )
