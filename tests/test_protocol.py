"""NDJSON 協定測試：編碼、解碼、黏包與半包。"""

import json
import socket
import unittest

from quotesys.transport.protocol import (
    MAX_MESSAGE_BYTES,
    MessageReader,
    ProtocolError,
    decode_message,
    encode_message,
)


class EncodeTest(unittest.TestCase):
    def test_encode_appends_newline(self):
        self.assertTrue(encode_message({"type": "ping"}).endswith(b"\n"))

    def test_encode_is_utf8(self):
        raw = encode_message({"text": "中文"})
        self.assertIn("中文".encode("utf-8"), raw)

    def test_encode_compact_json(self):
        raw = encode_message({"a": 1, "b": 2})
        self.assertEqual(raw, b'{"a":1,"b":2}\n')

    def test_encode_rejects_non_dict(self):
        with self.assertRaises(ProtocolError):
            encode_message(["a"])

    def test_encode_rejects_unserializable(self):
        with self.assertRaises(ProtocolError):
            encode_message({"when": object()})

    def test_encode_rejects_oversized(self):
        with self.assertRaises(ProtocolError) as ctx:
            encode_message({"text": "x" * MAX_MESSAGE_BYTES})
        self.assertEqual(ctx.exception.code, "too_large")


class DecodeTest(unittest.TestCase):
    def test_round_trip(self):
        payload = {"type": "chat", "text": "嗨"}
        self.assertEqual(decode_message(encode_message(payload).strip()), payload)

    def test_decode_ignores_surrounding_spaces(self):
        self.assertEqual(decode_message(b'  {"a":1}  '), {"a": 1})

    def test_decode_rejects_bad_json(self):
        with self.assertRaises(ProtocolError) as ctx:
            decode_message(b"{oops}")
        self.assertEqual(ctx.exception.code, "bad_json")

    def test_decode_rejects_non_object(self):
        with self.assertRaises(ProtocolError):
            decode_message(b"[1,2,3]")

    def test_decode_rejects_invalid_utf8(self):
        with self.assertRaises(ProtocolError) as ctx:
            decode_message(b"\xff\xfe")
        self.assertEqual(ctx.exception.code, "bad_encoding")

    def test_decode_rejects_empty(self):
        with self.assertRaises(ProtocolError):
            decode_message(b"   ")

    def test_decode_rejects_oversized(self):
        with self.assertRaises(ProtocolError):
            decode_message(b"{" + b'"a":1' * MAX_MESSAGE_BYTES + b"}")


class ReaderTest(unittest.TestCase):
    def setUp(self):
        self.left, self.right = socket.socketpair()
        self.reader = MessageReader(self.left)

    def tearDown(self):
        self.left.close()
        self.right.close()

    def test_single_message(self):
        self.right.sendall(b'{"type":"ping"}\n')
        self.assertEqual(self.reader.read(), {"type": "ping"})

    def test_two_messages_in_one_packet(self):
        self.right.sendall(b'{"n":1}\n{"n":2}\n')
        self.assertEqual(self.reader.read(), {"n": 1})
        self.assertEqual(self.reader.read(), {"n": 2})

    def test_message_split_across_packets(self):
        self.right.sendall(b'{"type":"ch')
        self.right.sendall(b'at"}\n')
        self.assertEqual(self.reader.read(), {"type": "chat"})

    def test_eof_raises(self):
        self.right.close()
        with self.assertRaises(EOFError):
            self.reader.read()

    def test_incomplete_message_raises(self):
        self.right.sendall(b'{"type":')
        self.right.close()
        with self.assertRaises(ProtocolError) as ctx:
            self.reader.read()
        self.assertEqual(ctx.exception.code, "incomplete")

    def test_buffer_overflow_raises(self):
        reader = MessageReader(self.left, max_bytes=16)
        self.right.sendall(b'{"a":"' + b"x" * 30)
        with self.assertRaises(ProtocolError) as ctx:
            reader.read()
        self.assertEqual(ctx.exception.code, "too_large")

    def test_line_wrapper_is_valid_json(self):
        self.right.sendall(encode_message({"type": "ping"}))
        json.dumps(self.reader.read())


if __name__ == "__main__":
    unittest.main()
