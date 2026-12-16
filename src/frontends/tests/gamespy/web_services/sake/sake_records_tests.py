import unittest

from core.contracts.http_data import HttpData
from frontends.gamespy.protocols.web_services.modules.sake.contracts.requests import (
    CreateRecordRequest,
    GetRecordLimitRequest,
    GetSpecificRecordsRequest,
    RateRecordRequest,
)

FIELDS = "<fields><string>score</string><string>recordid</string></fields>"


def soap(command, params="", table="players", credentials=""):
    return (
        '<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">'
        f'<soap:Body><{command} xmlns="http://gamespy.net/sake">'
        f"<gameid>1</gameid><tableid>{table}</tableid>{credentials}{params}"
        f"</{command}></soap:Body></soap:Envelope>"
    )


def score(value):
    return (
        "<values><RecordField><name>score</name><value><intValue>"
        f"<value>{value}</value></intValue></value></RecordField></values>"
    )


def specific(record_id):
    return f"<recordids><int>{record_id}</int></recordids>{FIELDS}"


def vote(record_id, rating):
    return f"<recordid>{record_id}</recordid><rating>{rating}</rating>"


class SakeContractTests(unittest.TestCase):
    def test_wire_value_types(self):
        def parse(kind, value):
            field = score(value).replace("intValue", kind)
            return CreateRecordRequest.gs_parse(
                HttpData(
                    path=None,
                    body=soap("CreateRecord", field),
                    headers={"SessionToken": "token"},
                )
            ).records["score"]["value"]

        self.assertIs(parse("booleanValue", "false"), False)
        self.assertIs(parse("booleanValue", "1"), True)
        self.assertEqual(parse("unicodeStringValue", ""), "")
        self.assertEqual(parse("shortValue", "-32768"), -32768)
        for kind, value in (
            ("byteValue", "256"),
            ("shortValue", "32768"),
            ("floatValue", "NaN"),
            ("binaryDataValue", "!"),
        ):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                parse(kind, value)

    def test_single_element_arrays_and_limits(self):
        def request(cmd, payload=""):
            return HttpData(
                path=None, body=soap(cmd, payload), headers={"sessiontoken": "opaque"}
            )

        parsed = GetSpecificRecordsRequest.gs_parse(
            request("GetSpecificRecords", specific(9))
        )
        self.assertEqual(parsed.record_ids, {"int": ["9"]})
        self.assertEqual(parsed.fields, {"string": ["score", "recordid"]})
        self.assertIsInstance(
            GetRecordLimitRequest.gs_parse(request("GetRecordLimit")),
            GetRecordLimitRequest,
        )
        with self.assertRaises(ValueError):
            RateRecordRequest.gs_parse(request("RateRecord", vote(9, 256)))
