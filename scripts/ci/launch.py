"""Select the isolated fixture directory before loading any application modules."""

import json
import runpy
import sys
from pathlib import Path
import core

directory, module = sys.argv[1:3]
core.CONFIG_DIR = Path(directory)
from core.settings import runtime_options

fixture = core.CONFIG_DIR.with_suffix(".fixture")
if fixture.exists():
    runtime_options.update(json.loads(fixture.read_text()))
sys.argv = [module, *sys.argv[3:]]
if module.endswith(".py"):
    runpy.run_path(module, run_name="__main__")
else:
    runpy.run_module(module, run_name="__main__", alter_sys=True)
