"""Select a built-in deployment before importing the service."""

import runpy
import sys

from . import deployments


def main():
    profile, module = sys.argv[1:3]
    if profile not in deployments.DEPLOYMENTS or not module.startswith("frontends."):
        raise SystemExit("Unknown deployment or frontend")
    deployments.DEPLOYMENT = profile
    sys.argv = [module, *sys.argv[3:]]
    runpy.run_module(module, run_name="__main__", alter_sys=True)


if __name__ == "__main__":
    main()
