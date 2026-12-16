import unittest
from unittest.mock import Mock

from frontends.gamespy.library.abstractions.server_launcher import ServiceBase
from frontends.gamespy.library.exceptions.general import UniSpyException


class LifecycleTests(unittest.TestCase):
    def test_heartbeat_failure_does_not_stop_scheduler(self):
        service = Mock()
        service._post_task.side_effect = [UniSpyException("offline"), None]
        ServiceBase._run_heartbeat(service)
        ServiceBase._run_heartbeat(service)
        self.assertEqual(service._post_task.call_count, 2)
        service._logger.warn.assert_called_once_with("offline")
