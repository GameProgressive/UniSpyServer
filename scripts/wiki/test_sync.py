import re
import tempfile
import unittest
from pathlib import Path

from sync import DEFAULT_REPO, publish, render


class WikiTests(unittest.TestCase):
    def test_navigation(self):
        pages, _ = render()
        base = f"https://github.com/{DEFAULT_REPO}/wiki/"
        for name, body in pages.items():
            for target in re.findall(re.escape(base) + r"([\w-]+)", body):
                self.assertIn(target, pages, name)
            if not name.startswith("_"):
                self.assertIn(f"({base}{name})", pages["_Sidebar"])
        diagrams = pages["Architecture"].count("```mermaid")
        self.assertGreater(diagrams, 0)
        self.assertEqual(
            sum(body.count("```mermaid") for body in pages.values()), 2 * diagrams
        )

    def test_manual_edits(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            other = root / "Other.md"
            other.write_text("keep")
            pages = {"Home": "first", "Guide": "guide"}
            self.assertEqual(publish(root, pages, {}), 2)
            self.assertEqual(publish(root, pages, {}), 0)
            pages["Home"] = "second"
            self.assertEqual(publish(root, pages, {}), 1)
            home = (root / "Home.md").read_bytes()
            guide = root / "Guide.md"
            guide.write_text(guide.read_text() + "manual")
            pages["Home"] = "third"
            with self.assertRaises(ValueError):
                publish(root, pages, {})
            self.assertEqual(home, (root / "Home.md").read_bytes())
            with self.assertRaises(ValueError):
                publish(root, {"Other": "overwrite"}, {})
            self.assertEqual(other.read_text(), "keep")
