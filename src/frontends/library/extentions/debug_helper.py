import argparse
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from typing import TYPE_CHECKING

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

if TYPE_CHECKING:
    from ..abstractions.server_launcher import ServicesFactory


class FileChangeHandler(FileSystemEventHandler):
    def __init__(self, changed: Event):
        super().__init__()
        self.changed = changed

    def on_any_event(self, event):
        if event.is_directory or event.event_type not in {
            "created",
            "modified",
            "moved",
            "deleted",
        }:
            return
        if any(
            os.fsdecode(path).endswith(".py")
            for path in (event.src_path, getattr(event, "dest_path", ""))
            if path
        ):
            self.changed.set()


def _stop(process: subprocess.Popen) -> None:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


class DebugHelper:
    def __init__(self, folder_path: str, factory: "ServicesFactory") -> None:
        self._folder_path = folder_path
        self._factory = factory

    def start(self) -> None:
        # Standalone protocol launchers also use this entry point.
        self.watch_if_requested(self._folder_path)
        self._factory.start()

    @staticmethod
    def watch_if_requested(folder_path: str | Path) -> None:
        parser = argparse.ArgumentParser(allow_abbrev=False)
        parser.add_argument(
            "--debug", action="store_true", help="Reload on Python changes"
        )
        parser.add_argument("--deployment")
        args = parser.parse_args()
        if not args.debug:
            return

        root = Path(folder_path).resolve()
        changed = Event()
        observer = Observer()
        observer.schedule(FileChangeHandler(changed), str(root), recursive=True)
        core = root.parent / "core"
        if root.name == "frontends" and core.is_dir():
            observer.schedule(FileChangeHandler(changed), str(core), recursive=True)
            print(f"Watching {core} for Python changes", flush=True)
        observer.start()
        print(f"Watching {root} for Python changes", flush=True)
        try:
            # A separate cache avoids stale bytecode on same-size, same-second edits.
            with TemporaryDirectory() as cache:
                spec = getattr(sys.modules["__main__"], "__spec__", None)
                entry = ["-m", spec.name] if spec else [sys.argv[0]]
                # Omit --debug so only the parent watches the source tree.
                command = [
                    sys.executable,
                    "-B",
                    "-X",
                    f"pycache_prefix={cache}",
                    "-u",
                    *entry,
                    *([f"--deployment={args.deployment}"] if args.deployment else []),
                ]
                while True:
                    process = subprocess.Popen(command)
                    try:
                        while not changed.wait(0.25):
                            if process.poll() is not None:
                                print(
                                    f"Frontend exited ({process.returncode}). Waiting for edits.",
                                    flush=True,
                                )
                                changed.wait()
                        while changed.is_set():
                            changed.clear()
                            changed.wait(0.3)
                        print(
                            "Python files changed. Restarting frontend...", flush=True
                        )
                    finally:
                        _stop(process)
        except KeyboardInterrupt:
            pass
        finally:
            observer.stop()
            observer.join()
        raise SystemExit(0)
