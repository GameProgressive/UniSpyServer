import logging
import re
import unittest

from core.listener import format_event
from core.log_manager import ColoredFormatter, LogFormatter, LogManager


class LogFormatTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(setattr, LogFormatter, "widths", LogFormatter.widths)

    def test_global_level_colon_and_no_address_padding(self):
        LogManager.configure_widths(["gs.nn", "activision.tonyhawk"])
        for name, level, message, expected in (
            (
                "unispy",
                logging.INFO,
                format_event("upload", "POST {}"),
                "[INFO]: [upload]    : POST {}",
            ),
            (
                "unispy",
                logging.INFO,
                format_event("fetch", "200 {}"),
                "[INFO]: [fetch]     : 200 {}",
            ),
            ("backend", logging.WARNING, "unavailable", "[WARN]: unavailable"),
            ("backend", logging.DEBUG, "ready", "[DEBUG]: ready"),
        ):
            with self.subTest(name=name, expected=expected):
                record = logging.LogRecord(name, level, "", 0, message, (), None)
                line = LogFormatter().format(record)
                self.assertEqual(line[20:], f"[{name}]".ljust(15) + " " + expected)
                self.assertEqual(
                    re.sub(r"\x1b\[[0-9;]*m", "", ColoredFormatter().format(record)),
                    line,
                )

    def test_service_level_still_has_no_colon(self):
        LogManager.configure_widths(["gs.pcm"])
        message = format_event("recv", "b'abc'", prefix="[127.0.0.1:80]")
        record = logging.LogRecord("gs.pcm", logging.INFO, "", 0, message, (), None)
        self.assertEqual(
            LogFormatter().format(record)[20:],
            "[gs] [pcm] [INFO]  [127.0.0.1:80]          [recv]      : b'abc'",
        )

    def test_columns_and_colors(self):
        plain, console = LogFormatter(), ColoredFormatter()
        LogManager.configure_widths(["gs.nn", "gs.pcm"])
        self.assertEqual(LogFormatter.widths, (4, 5))
        LogManager.configure_widths(["gs.nn", "ea.cncladder", "activision.tonyhawk"])
        self.assertEqual(LogFormatter.widths, (7, 7))
        columns = set()
        for name, level, endpoint, event in [
            ("gs.nn", logging.INFO, "[127.0.0.1:80]", "recv"),
            ("ea.cncladder", logging.WARNING, "[192.168.1.100:38224]", "error"),
            ("activision.tonyhawk", logging.DEBUG, "[255.255.255.255:65535]", "=>"),
        ]:
            message = format_event(event, "payload", prefix=endpoint)
            record = logging.LogRecord(name, level, "", 0, message, (), None)
            colored = console.format(record)
            line = plain.format(record)
            self.assertEqual(line, re.sub(r"\x1b\[[0-9;]*m", "", colored))
            self.assertEqual(record.levelname, logging.getLevelName(level))
            self.assertIn(
                "[WARN]" if level == logging.WARNING else f"[{record.levelname}]", line
            )
            columns.add(
                (
                    line.index(endpoint),
                    line.index(f"[{event}]"),
                    line.index(": payload"),
                )
            )
        self.assertEqual(len(columns), 1)

    def test_short_service_labels_are_distinct_and_stable(self):
        cases = {
            "ea.theater": ("ea", "theat"),
            "ea.theaterudp": ("ea", "thudp"),
            "ea.theaterserver": ("ea", "thsrv"),
            "ea.theaterserverudp": ("ea", "thsud"),
            "dwc.pokemongamesync": ("dwc", "pksyn"),
            "dwc.pokemonglobalterminalgen4": ("dwc", "pkgt4"),
            "dwc.pokemonglobalterminalgen5": ("dwc", "pkgt5"),
            "dwc.pokemongts": ("dwc", "pkgts"),
            "dwc.pokemonplaza": ("dwc", "pkplz"),
            "dwc.pokemonvalidation": ("dwc", "pkval"),
            "activision.tonyhawk": ("activ", "tonyh"),
            "gs.pcm": ("gs", "pcm"),
        }
        formatter = LogFormatter()
        for names in (list(cases), ["dwc.pokemongts"]):
            LogManager.configure_widths(names)
            labels = set()
            for name in names:
                record = logging.LogRecord(name, logging.INFO, "", 0, "test", (), None)
                line = formatter.format(record)
                module, service = cases[name]
                pair = tuple(line.split()[2:4])
                self.assertEqual(pair, (f"[{module}]", f"[{service}]"))
                self.assertEqual(record.name, name)
                labels.add(pair)
            self.assertEqual(len(labels), len(names))

    def test_lifecycle_has_no_suffix(self):
        for event in ("connect", "disconnect"):
            self.assertEqual(
                format_event(event, prefix="[127.0.0.1:80]"),
                f"[127.0.0.1:80]          [{event}]",
            )

    def test_long_address_is_preserved(self):
        endpoint = "[2001:db8:1111:2222:3333:4444:5555:6666:65535]"
        self.assertEqual(
            format_event("send", "data", prefix=endpoint),
            endpoint + " [send]      : data",
        )
