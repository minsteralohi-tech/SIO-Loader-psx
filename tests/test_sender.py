from pathlib import Path
import importlib.util
import struct
import tempfile
import unittest


SCRIPT = Path(__file__).parents[1] / "tools" / "send_exe.py"
SPEC = importlib.util.spec_from_file_location("send_exe", SCRIPT)
send_exe = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(send_exe)


class FakeSerial:
    def __init__(self, incoming=b""):
        self.incoming = bytearray(incoming)
        self.outgoing = bytearray()

    def read(self, size):
        if not self.incoming:
            return b""
        result = bytes(self.incoming[:size])
        del self.incoming[:size]
        return result

    def write(self, data):
        self.outgoing.extend(data)
        return len(data)

    def flush(self):
        pass


class NoPsV2Peer:
    """Minimal stateful PS1 peer used to exercise a complete host upload."""

    def __init__(self, body_size, retry_first_chunk=False):
        self.incoming = bytearray()
        self.outgoing = bytearray()
        self.body_size = body_size
        self.state = "command"
        self.header_and_metadata = bytearray()
        self.chunk = bytearray()
        self.received = bytearray()
        self.retry_first_chunk = retry_first_chunk
        self.retried = False

    def read(self, size):
        if not self.incoming:
            return b""
        result = bytes(self.incoming[:size])
        del self.incoming[:size]
        return result

    def write(self, data):
        data = bytes(data)
        self.outgoing.extend(data)

        if self.state == "command":
            self.assert_bytes(data, b"SEXE")
            self.incoming.extend(b"OKV2")
            self.state = "upgrade"
        elif self.state == "upgrade":
            self.assert_bytes(data, b"UPV2")
            self.incoming.extend(b"OKAY")
            self.state = "header"
        elif self.state == "header":
            self.header_and_metadata.extend(data)
            if len(self.header_and_metadata) == 2048 + 16:
                self.state = "body"
        elif self.state == "body":
            self.chunk.extend(data)
            expected = min(2048, self.body_size - len(self.received))
            if len(self.chunk) == expected:
                self.incoming.extend(b"CHEK")
                self.state = "checksum"
        elif self.state == "checksum":
            expected = struct.pack("<I", sum(self.chunk) & 0xFFFFFFFF)
            self.assert_bytes(data, expected)
            if self.retry_first_chunk and not self.retried:
                self.retried = True
                self.chunk.clear()
                self.incoming.extend(b"ERR!")
                self.state = "body"
                return len(data)
            self.received.extend(self.chunk)
            self.chunk.clear()
            self.incoming.extend(b"MORE")
            self.state = (
                "done" if len(self.received) == self.body_size else "body"
            )
        else:
            raise AssertionError(f"unexpected write in state {self.state}")

        return len(data)

    def flush(self):
        pass

    @staticmethod
    def assert_bytes(actual, expected):
        if actual != expected:
            raise AssertionError(f"{actual!r} != {expected!r}")


class SenderTests(unittest.TestCase):
    def test_wait_tag_ignores_tty_prefix(self):
        peer = FakeSerial(b"loader ready\r\nOKV2")
        self.assertEqual(send_exe.wait_tag(peer, {b"OKV2"}, 0.1), b"OKV2")

    def test_parse_exe_pads_body_to_sector(self):
        header = bytearray(2048)
        header[:8] = b"PS-X EXE"
        struct.pack_into("<I", header, 0x10, 0x80010000)
        struct.pack_into("<II", header, 0x18, 0x80010000, 3)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.exe"
            path.write_bytes(header + b"abc")
            parsed_header, body, entry, load, text_size = send_exe.parse_exe(path)

        self.assertEqual(parsed_header, header)
        self.assertEqual(body[:3], b"abc")
        self.assertEqual(len(body), 2048)
        self.assertEqual(entry, 0x80010000)
        self.assertEqual(load, 0x80010000)
        self.assertEqual(text_size, 3)

    def test_write_all_honors_split_size(self):
        peer = FakeSerial()
        send_exe.write_all(peer, b"abcdefgh", 3, 0)
        self.assertEqual(peer.outgoing, b"abcdefgh")

    def test_complete_v2_upload(self):
        header = bytearray(2048)
        header[:8] = b"PS-X EXE"
        struct.pack_into("<I", header, 0x10, 0x80010000)
        struct.pack_into("<II", header, 0x18, 0x80010000, 2051)
        payload = bytes((index * 17) & 0xFF for index in range(2051))

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.exe"
            path.write_bytes(header + payload)
            peer = NoPsV2Peer(4096, retry_first_chunk=True)
            send_exe.send_exe(peer, path, 2048, 0, 0.1)

        self.assertEqual(peer.state, "done")
        self.assertTrue(peer.retried)
        self.assertEqual(peer.received[:len(payload)], payload)
        self.assertEqual(peer.received[len(payload):], bytes(4096 - len(payload)))
        metadata = peer.header_and_metadata[2048:]
        entry, load, size, checksum = struct.unpack("<IIII", metadata)
        self.assertEqual(entry, 0x80010000)
        self.assertEqual(load, 0x80010000)
        self.assertEqual(size, 4096)
        self.assertEqual(checksum, sum(peer.received) & 0xFFFFFFFF)


if __name__ == "__main__":
    unittest.main()
