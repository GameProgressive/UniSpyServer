import unittest

from frontends.nintendo_wifi_connection.library.form import (
    decode_dwc_form,
    encode_dwc_form,
)


class NasWireTests(unittest.TestCase):
    def test_legacy_alphabets_and_terminator(self):
        for unitcd in ("0", "1"):
            fields = {"ingamesn": "日本😀", "unitcd": unitcd}
            self.assertEqual(decode_dwc_form(encode_dwc_form(fields)), fields)
        self.assertEqual(
            encode_dwc_form({"returncd": "001", "retry": "0"}),
            b"returncd=MDAx&retry=MA**\r\n",
        )
        self.assertEqual(
            encode_dwc_form({"a": "~~~", "b": "???"}), b"a=fn5.&b=Pz8-\r\n"
        )
        self.assertEqual(decode_dwc_form(b"a=fn5>&b=Pz8?"), {"a": "~~~", "b": "???"})
