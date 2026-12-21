import subprocess
import unittest
from unittest.mock import patch

from backends.services import verification


class VerificationTests(unittest.TestCase):
    def test_private_input_and_timeout(self):
        with patch.object(
            subprocess, "run", side_effect=subprocess.TimeoutExpired("worker", 15)
        ) as launch:
            with self.assertRaises(RuntimeError):
                verification.run("fesl", "private-value")
            self.assertNotIn("private-value", str(launch.call_args.args))
            self.assertIn(b"private-value", launch.call_args.kwargs["input"])

    def test_failed_or_malformed_reply(self):
        for status, data in [(1, b"true"), (0, b"")]:
            with patch.object(
                subprocess,
                "run",
                return_value=subprocess.CompletedProcess([], status, data),
            ):
                with self.assertRaises(RuntimeError):
                    verification.run("buddy_verify", [], "")
