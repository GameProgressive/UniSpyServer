import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from backends.protocols.gamespy.server_browser.v1.data import get_peer_group_channel


class DataFetchTests(unittest.TestCase):
    def test_catalog_read_does_not_guess_chat_channels(self):
        db = Mock()
        db.query.return_value.select_from.return_value.join.return_value.where.return_value.all.return_value = [
            SimpleNamespace(group_id=7, room_name="Room")
        ]
        rooms = get_peer_group_channel("example", db, {})
        self.assertEqual([(r.group_id, r.room_name) for r in rooms], [(7, "Room")])
        db.query.assert_called_once()
