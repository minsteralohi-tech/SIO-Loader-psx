#!/usr/bin/env python3
"""Send a PS-X EXE with the NoPS/UniROM V2 protocol and monitor TTY."""

from argparse import ArgumentParser
from pathlib import Path
import struct
import sys
import time


HEADER_SIZE = 2048
CHUNK_SIZE = 2048


def write_all(serial_port, data: bytes, write_size: int, delay: float) -> None:
    view = memoryview(data)
    offset = 0

    while offset < len(view):
        end = min(offset + write_size, len(view))
        written = serial_port.write(view[offset:end])
        if not written:
            raise TimeoutError("serial write timed out")
        offset += written
        if delay and offset < len(view):
            time.sleep(delay)
    serial_port.flush()


def wait_tag(serial_port, expected: set[bytes], timeout: float) -> bytes:
    deadline = time.monotonic() + timeout
    window = bytearray()

    while time.monotonic() < deadline:
        value = serial_port.read(1)
        if not value:
            continue
        window.extend(value)
        if len(window) > 4:
            del window[:-4]
        current = bytes(window)
        if current in expected:
            return current

    names = ", ".join(sorted(tag.decode("ascii") for tag in expected))
    raise TimeoutError(f"timed out waiting for {names}")


def parse_exe(path: Path) -> tuple[bytes, bytes, int, int, int]:
    data = path.read_bytes()
    if len(data) < HEADER_SIZE or data[:8] != b"PS-X EXE":
        raise ValueError("not a PS-X EXE")

    entry = struct.unpack_from("<I", data, 0x10)[0]
    load_address, text_size = struct.unpack_from("<II", data, 0x18)
    if len(data) < HEADER_SIZE + text_size:
        available = len(data) - HEADER_SIZE
        raise ValueError(
            f"header declares {text_size} body bytes, file has {available}"
        )

    padded = data + bytes((-len(data)) % CHUNK_SIZE)
    return (
        padded[:HEADER_SIZE],
        padded[HEADER_SIZE:],
        entry,
        load_address,
        text_size,
    )


def send_exe(serial_port, path: Path, write_size: int, delay: float,
             timeout: float) -> None:
    header, body, entry, load_address, text_size = parse_exe(path)
    checksum = sum(body) & 0xFFFFFFFF

    print(f"entry       : 0x{entry:08X}")
    print(f"load address: 0x{load_address:08X}")
    print(f"EXE body    : {text_size} bytes")
    print(f"wire body   : {len(body)} bytes")

    write_all(serial_port, b"SEXE", write_size, delay)
    wait_tag(serial_port, {b"OKV2"}, timeout)
    write_all(serial_port, b"UPV2", write_size, delay)
    wait_tag(serial_port, {b"OKAY"}, timeout)

    metadata = struct.pack(
        "<IIII", entry, load_address, len(body), checksum
    )
    write_all(serial_port, header + metadata, write_size, delay)

    sent = 0
    retries = 0
    while sent < len(body):
        chunk = body[sent:sent + CHUNK_SIZE]

        while True:
            write_all(serial_port, chunk, write_size, delay)
            wait_tag(serial_port, {b"CHEK"}, timeout)
            write_all(
                serial_port,
                struct.pack("<I", sum(chunk) & 0xFFFFFFFF),
                write_size,
                delay,
            )
            response = wait_tag(serial_port, {b"MORE", b"ERR!"}, timeout)
            if response == b"MORE":
                break
            retries += 1

        sent += len(chunk)
        percent = sent * 100 // len(body)
        retry_text = f", retries {retries}" if retries else ""
        print(
            f"\rsending: {percent:3d}% ({sent}/{len(body)}{retry_text})",
            end="",
            flush=True,
        )

    print("\ndone - the PS1 should now be running the uploaded EXE")


def monitor(serial_port) -> None:
    print("TTY monitor active; press Ctrl+C to stop.")
    while True:
        data = serial_port.read(256)
        if data:
            sys.stdout.buffer.write(data)
            sys.stdout.buffer.flush()


def create_parser() -> ArgumentParser:
    parser = ArgumentParser(
        description="NoPS V2 PS-X EXE sender and serial TTY monitor"
    )
    parser.add_argument("port", help="COM3 or /dev/ttyUSB0")
    parser.add_argument("exe", type=Path, nargs="?", help="PS-X EXE to send")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--write-size", type=int, default=2048)
    parser.add_argument("--delay", type=float, default=0.0)
    parser.add_argument("--timeout", type=float, default=8.0)
    parser.add_argument(
        "--monitor",
        action="store_true",
        help="display TTY output after a successful upload",
    )
    parser.add_argument(
        "--listen",
        action="store_true",
        help="do not upload; only display incoming TTY output",
    )
    return parser


def main() -> None:
    parser = create_parser()
    args = parser.parse_args()

    if args.listen and args.exe:
        parser.error("--listen does not accept an EXE")
    if not args.listen and not args.exe:
        parser.error("an EXE is required unless --listen is used")
    if args.write_size < 1:
        parser.error("--write-size must be positive")
    if args.delay < 0 or args.timeout <= 0:
        parser.error("--delay must be nonnegative and --timeout positive")

    try:
        import serial
    except ImportError:
        parser.exit(2, "pyserial is required: python -m pip install pyserial\n")

    try:
        with serial.Serial(
            args.port,
            args.baud,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_TWO,
            timeout=0.1,
            write_timeout=args.timeout,
        ) as serial_port:
            serial_port.reset_input_buffer()
            serial_port.reset_output_buffer()
            time.sleep(0.2)

            if args.listen:
                monitor(serial_port)
                return

            send_exe(
                serial_port,
                args.exe,
                args.write_size,
                args.delay,
                args.timeout,
            )
            if args.monitor:
                monitor(serial_port)
    except KeyboardInterrupt:
        print("\nmonitor stopped")
    except (OSError, TimeoutError, ValueError, serial.SerialException) as error:
        parser.exit(1, f"serial transfer failed: {error}\n")


if __name__ == "__main__":
    main()

