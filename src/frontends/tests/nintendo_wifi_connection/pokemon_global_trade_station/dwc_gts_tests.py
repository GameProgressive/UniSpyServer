import unittest

from frontends.nintendo_wifi_connection.library import pokemon


class WrapperVectors(unittest.TestCase):
    def test_reference_queries(self):
        payload = bytes((0, 1, 127, 128, 254, 255))
        for pid, encoded, body in [
            (0, "SjssHQAEQs4=", b""),
            (0x12345678, "SjsoDO4vhdYUeLUzm7E=", payload),
            (0xFFFFFFFF, "Sjsq5OGodaFr6v8J4wo=", payload),
        ]:
            self.assertEqual(pokemon.decode_payload(pid, encoded), body)
            self.assertEqual(pokemon.encode_payload(pid, body), encoded)
            with self.assertRaisesRegex(ValueError, "pid"):
                pokemon.decode_payload(pid ^ 1, encoded)
        with self.assertRaisesRegex(ValueError, "check sum"):
            pokemon.decode_payload(0x12345678, "SjsoDO4vhdYUeLUzm7A=")
        for malformed in ("SjssHQAEQs4", "?", "AA==", "Sb+/"):
            with self.assertRaisesRegex(ValueError, "data length"):
                pokemon.decode_payload(0, malformed)
