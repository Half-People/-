"""客戶端核心測試：連線、傳送、接收與斷線處理。"""

import time
import unittest

from quotesys.transport.client import RoomClient
from tests.support import ServerTestCase


class ClientTestCase(ServerTestCase):
    def make(self, name="測試員", inbox=None):
        client = RoomClient("127.0.0.1", self.port, name, on_message=inbox.append if inbox is not None else None)
        client.connect()
        self.addCleanup(client.close)
        return client

    @staticmethod
    def wait_for(inbox, kind, timeout=3.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            for message in list(inbox):
                if message.get("type") == kind:
                    return message
            time.sleep(0.02)
        raise AssertionError(f"等不到 {kind}，目前收到：{inbox}")


class ConnectTest(ClientTestCase):
    def test_connect_returns_welcome(self):
        inbox = []
        client = RoomClient("127.0.0.1", self.port, "小明", on_message=inbox.append)
        welcome = client.connect()
        self.addCleanup(client.close)
        self.assertEqual(welcome["type"], "welcome")
        self.assertTrue(client.connected)

    def test_join_sets_name(self):
        inbox = []
        client = self.make("小明", inbox)
        self.wait_for(inbox, "joined")
        self.assertEqual(client.name, "小明")

    def test_server_name_is_captured(self):
        client = self.make()
        self.assertIn("報價", client.server_name or "")

    def test_connect_to_closed_port_raises(self):
        client = RoomClient("127.0.0.1", 1, "無人")
        with self.assertRaises(OSError):
            client.connect()

    def test_close_is_idempotent(self):
        client = self.make()
        client.close()
        client.close()
        self.assertFalse(client.connected)


class SendTest(ClientTestCase):
    def test_chat_round_trip(self):
        inbox = []
        client = self.make("小明", inbox)
        self.assertTrue(client.chat("測試訊息"))
        self.assertEqual(self.wait_for(inbox, "chat")["text"], "測試訊息")

    def test_ask_round_trip(self):
        inbox = []
        client = self.make("小明", inbox)
        client.ask("基礎版多少錢？")
        self.assertEqual(self.wait_for(inbox, "answer")["status"], "success")

    def test_command_round_trip(self):
        inbox = []
        client = self.make("小明", inbox)
        client.command("stats")
        self.assertIn("線上使用者", self.wait_for(inbox, "system")["text"])

    def test_rename_round_trip(self):
        inbox = []
        client = self.make("小明", inbox)
        client.rename("新名字")
        self.wait_for(inbox, "joined")
        self.assertEqual(client.name, "新名字")

    def test_submit_quote(self):
        inbox = []
        client = self.make("小明", inbox)
        client.submit_quote({"base": "std", "types": ["personal"]})
        self.assertGreater(self.wait_for(inbox, "quote")["quote_id"], 0)

    def test_ping(self):
        inbox = []
        client = self.make("小明", inbox)
        client.ping()
        self.assertEqual(self.wait_for(inbox, "pong")["type"], "pong")

    def test_send_without_connection(self):
        client = RoomClient("127.0.0.1", self.port, "無人")
        self.assertFalse(client.chat("x"))
        self.assertEqual(client.last_error, "尚未連線")

    def test_disconnect_callback(self):
        inbox = []
        client = self.make("小明", inbox)
        self.server.stop()
        self.wait_for(inbox, "disconnected")
        self.assertFalse(client.connected)


if __name__ == "__main__":
    unittest.main()
