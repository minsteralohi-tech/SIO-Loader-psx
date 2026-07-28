#!/usr/bin/env python3
"""Check the basic PS-X EXE fields emitted by the standalone build."""

from argparse import ArgumentParser
from pathlib import Path
import struct


def main() -> None:
    parser = ArgumentParser()
    parser.add_argument("path", type=Path)
    args = parser.parse_args()

    data = args.path.read_bytes()
    if data[:8] != b"PS-X EXE":
        raise SystemExit("bad PS-X EXE signature")

    entry, _gp, load, size = struct.unpack_from("<IIII", data, 0x10)
    if entry != 0x801E0000 or load != 0x801E0000:
        raise SystemExit(
            f"unexpected entry/load: {entry:#x}/{load:#x}"
        )
    if size == 0 or len(data) != 0x800 + size:
        raise SystemExit(
            f"invalid payload size: header={size}, file={len(data)}"
        )

    print(
        f"valid PS-EXE: entry={entry:#010x}, "
        f"load={load:#010x}, payload={size:#x}, file={len(data)}"
    )


if __name__ == "__main__":
    main()
