"""Prepare an offline catalogue on the device. Never connects to storage."""

import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("service", choices=["dnas", "tony_hawk", "team17"])
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.service == "dnas":
        from frontends.sony_computer_entertainment.protocols.dynamic_network_authentication_system.contracts.publication import (
            prepare,
        )
    elif args.service == "tony_hawk":
        from frontends.activision.protocols.tony_hawk.contracts.publication import (
            prepare,
        )
    else:
        from frontends.team17.protocols.content.contracts.publication import prepare
    data = prepare(args.source).model_dump_json()
    with args.output.open("x", encoding="utf-8") as out:
        out.write(data)


if __name__ == "__main__":
    main()
