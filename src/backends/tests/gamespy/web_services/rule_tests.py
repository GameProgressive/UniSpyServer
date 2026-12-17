import unittest

from backends.protocols.gamespy.web_services.atlas_operations import CounterRule
from backends.protocols.gamespy.web_services.atlas_rules import parse


class RuleTests(unittest.TestCase):
    def test_arithmetic(self):
        for op, answer in {
            "Add": -5,
            "Subtract": -9,
            "Multiply": -14,
            "Divide": -3,
            "Ratio": -3,
            "Maximum": 2,
            "Minimum": -7,
        }.items():
            with self.subTest(op=op):
                rule = CounterRule(
                    "Player", "wins", op, (("field", "wins"), ("key", 3)), 0
                )
                self.assertEqual(rule.calculate({"wins": -7}, {3: 2}, 0), answer)
                self.assertEqual(rule.calculate({"wins": -7}, {}, 0), -7)

    def test_qualifiers(self):
        for op, result in (
            ("Win", 0),
            ("Loss", 1),
            ("Tie", 2),
            ("Disconnect", 3),
            ("Desync", 4),
        ):
            rule = CounterRule("Player", "wins", op + "Increment", (("key", 7),), 0)
            self.assertEqual(rule.calculate({"wins": 3}, {7: 1}, result), 4)
            self.assertEqual(rule.calculate({"wins": 3}, {7: 0}, result), 3)
            self.assertEqual(rule.calculate({"wins": 3}, {7: 1}, (result + 1) % 5), 3)
            if result < 3:
                streak = CounterRule("Player", "wins", op + "Streak", (), 0)
                self.assertEqual(streak.calculate({"wins": 3}, {}, (result + 1) % 5), 0)
        with self.assertRaises(ValueError):
            rule.calculate({"wins": 2**63 - 1}, {7: 1}, 4)

    def test_invalid_documents(self):
        for xml in (
            "<!DOCTYPE Atlas><Atlas/>",
            "<Atlas/>",
            '<Atlas><Ruleset xmlSchemaVersion="3" version="1"/></Atlas>',
        ):
            with self.assertRaises(ValueError):
                parse(xml, "test", 2)
