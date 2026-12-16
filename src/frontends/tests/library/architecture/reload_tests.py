import os
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest


class ReloadTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix", "Uses SIGINT to stop the watcher")
    def test_library_reload(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            library = root / "library"
            library.mkdir()
            source = library / "example.py"
            source.write_text("value = 1")
            script = root / "run.py"
            script.write_text(
                "from frontends.gamespy.library.extentions.debug_helper import DebugHelper\n"
                "DebugHelper.watch_if_requested('.')\n"
                "from library.example import value\n"
                "import os, time\n"
                "with open('runs', 'a') as f: print(value, os.getpid(), file=f)\n"
                "time.sleep(60)\n"
            )
            env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[4]))
            watcher = subprocess.Popen(
                [sys.executable, str(script), "--debug"], cwd=root, env=env
            )

            def wait_for(value):
                deadline = time.monotonic() + 10
                runs = root / "runs"
                while time.monotonic() < deadline:
                    if runs.exists():
                        lines = runs.read_text().splitlines()
                        if lines and lines[-1].startswith(f"{value} "):
                            return lines
                    time.sleep(0.05)
                self.fail(f"Missing value {value}")

            try:
                wait_for(1)
                for i in range(2, 5):
                    source.write_text(f"value = {i}")
                wait_for(4)
                replacement = root / "replacement.tmp"
                replacement.write_text("value = 5")
                replacement.replace(source)
                lines = wait_for(5)
                self.assertEqual([s.split()[0] for s in lines], ["1", "4", "5"])
                self.assertEqual(len({s.split()[1] for s in lines}), 3)
            finally:
                watcher.send_signal(signal.SIGINT)
                watcher.wait(timeout=10)
            self.assertEqual(watcher.returncode, 0)
