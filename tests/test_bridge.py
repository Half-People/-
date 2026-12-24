"""UI 橋接測試：前端會用到的每一支指令都在這裡驗一次。

這層不依賴 webui2，所以可以用一般 unittest 跑；webui2 只是把瀏覽器接到同一支 dispatch。
"""

import time
import unittest

from quotesys.config import AppPaths
from quotesys.ui.bridge import Bridge
from tests.support import TempDirMixin


class BridgeTestCase(TempDirMixin):
    def setUp(self):
        super().setUp()
        self.bridge = Bridge(AppPaths.in_directory(self._dir))

    def tearDown(self):
        self.bridge.shutdown()
        super().tearDown()

    def start(self, port=0):
        result = self.bridge.dispatch("server.start", {"port": port, "host": "127.0.0.1"})
        self.assertTrue(result["ok"], result)
        return result["port"]

    def call(self, command, **payload):
        return self.bridge.dispatch(command, payload)

    def connect(self, name="測試員"):
        port = self.start()
        result = self.call("client.connect", host="127.0.0.1", port=port, name=name)
        self.assertTrue(result["ok"], result)
        return result

    def messages(self, since=0):
        return self.call("client.messages", since=since)["messages"]

    def wait_for(self, kind, since=0, timeout=3.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            for message in self.messages(since):
                if message.get("type") == kind:
                    return message
            time.sleep(0.03)
        raise AssertionError(f"等不到 {kind}：{self.messages(since)}")


class DispatchTest(BridgeTestCase):
    def test_unknown_command(self):
        result = self.call("nope.nope")
        self.assertFalse(result["ok"])
        self.assertIn("未知的指令", result["error"])

    def test_dispatch_without_payload(self):
        self.assertTrue(self.bridge.dispatch("server.status")["ok"])

    def test_payload_defaults_to_empty(self):
        self.assertTrue(self.bridge.dispatch("quote.catalog", None)["ok"])


class ServerCommandTest(BridgeTestCase):
    def test_status_before_start(self):
        status = self.call("server.status")["status"]
        self.assertFalse(status["running"])
        self.assertEqual(status["online"], 0)
        self.assertTrue(status["db_path"])

    def test_start_and_stop(self):
        port = self.start()
        self.assertGreater(port, 0)
        status = self.call("server.status")["status"]
        self.assertTrue(status["running"])
        self.call("server.stop")
        self.assertFalse(self.call("server.status")["status"]["running"])

    def test_start_twice_is_safe(self):
        self.start()
        result = self.call("server.start", port=0)
        self.assertTrue(result["ok"])
        self.assertIn("已在執行", result["message"])

    def test_log_after_start(self):
        self.start()
        lines = self.call("server.log", limit=50)["lines"]
        self.assertTrue(lines)
        self.assertIn("level", lines[0])

    def test_questions_list(self):
        result = self.call("server.questions")
        self.assertEqual(len(result["questions"]), 34)
        self.assertEqual(result["stats"]["question_count"], 34)

    def test_add_question(self):
        result = self.call("server.add_question", question="測試問題？", answer="測試答案")
        self.assertTrue(result["ok"])
        self.assertIn("測試問題？", [row["question"] for row in result["questions"]])

    def test_add_question_missing_answer(self):
        result = self.call("server.add_question", question="只有問題")
        self.assertFalse(result["ok"])

    def test_delete_question(self):
        added = self.call("server.add_question", question="待刪除？", answer="x")
        result = self.call("server.delete_question", id=added["id"])
        self.assertTrue(result["deleted"])

    def test_quotes_empty(self):
        self.assertEqual(self.call("server.quotes")["quotes"], [])

    def test_quote_detail_missing(self):
        result = self.call("server.quote", id=999)
        self.assertFalse(result["ok"])

    def test_chat_empty(self):
        self.assertEqual(self.call("server.chat")["chat"], [])


class ClientCommandTest(BridgeTestCase):
    def test_connect(self):
        result = self.connect()
        self.assertTrue(result["client"]["connected"])
        self.assertEqual(result["client"]["name"], "測試員")

    def test_messages_after_connect(self):
        self.connect()
        kinds = [message["type"] for message in self.messages()]
        self.assertIn("welcome", kinds)
        self.assertEqual(self.wait_for("joined")["name"], "測試員")

    def test_send_chat(self):
        self.connect()
        last = self.bridge._seq
        self.call("client.send", text="哈囉")
        message = self.wait_for("chat", since=last)
        self.assertEqual(message["text"], "哈囉")

    def test_send_empty_text(self):
        self.connect()
        self.assertFalse(self.call("client.send", text="  ")["ok"])

    def test_ask(self):
        self.connect()
        last = self.bridge._seq
        self.call("client.ask", question="基礎版多少錢？")
        self.assertEqual(self.wait_for("answer", since=last)["status"], "success")

    def test_command(self):
        self.connect()
        last = self.bridge._seq
        self.call("client.command", name="who")
        self.assertIn("線上使用者", self.wait_for("system", since=last)["text"])

    def test_rename(self):
        self.connect()
        result = self.call("client.rename", name="新名字")
        self.assertTrue(result["ok"])
        time.sleep(0.2)
        self.assertEqual(self.call("client.status")["client"]["name"], "新名字")

    def test_messages_since_filters(self):
        self.connect()
        self.wait_for("joined")
        first = self.messages()
        self.assertTrue(first)
        last = first[-1]["seq"]
        self.assertEqual([m for m in self.messages(since=last) if m["seq"] <= last], [])

    def test_disconnect(self):
        self.connect()
        result = self.call("client.disconnect")
        self.assertFalse(result["client"]["connected"])

    def test_send_without_connection(self):
        result = self.call("client.send", text="x")
        self.assertFalse(result["ok"])
        self.assertIn("尚未連線", result["error"])

    def test_clear_messages(self):
        self.connect()
        self.call("client.clear")
        self.assertEqual(self.messages(), [])


class QuoteCommandTest(BridgeTestCase):
    SPEC = {"base": "std", "types": ["corporate"], "host_years": 1}

    def test_catalog(self):
        catalog = self.call("quote.catalog")["catalog"]
        self.assertEqual(catalog["currency"], "TWD")
        self.assertEqual(len(catalog["plans"]), 6)
        self.assertEqual(len(catalog["site_types"]), 10)
        self.assertEqual(len(catalog["addons"]), 12)
        self.assertEqual(catalog["rates"]["host_per_year"], 1000)

    def test_preview(self):
        result = self.call("quote.preview", spec=self.SPEC)
        self.assertTrue(result["ok"])
        self.assertEqual(result["quote"]["base"]["code"], "std")

    def test_preview_invalid(self):
        result = self.call("quote.preview", spec={"base": "basic", "types": ["ecommerce"]})
        self.assertFalse(result["ok"])
        self.assertTrue(result["problems"])

    def test_preview_requires_spec(self):
        self.assertFalse(self.call("quote.preview")["ok"])

    def test_submit_requires_connection(self):
        result = self.call("quote.submit", spec=self.SPEC)
        self.assertFalse(result["ok"])
        self.assertIn("連線", result["error"])

    def test_submit_after_connect(self):
        self.connect()
        result = self.call("quote.submit", spec=self.SPEC)
        self.assertTrue(result["ok"], result)

    def test_history_after_submit(self):
        self.connect()
        self.call("quote.submit", spec=self.SPEC)
        time.sleep(0.4)
        history = self.call("quote.history")["quotes"]
        self.assertTrue(history)
        self.assertEqual(history[0]["spec"]["base"], "std")

    def test_history_is_empty_initially(self):
        self.assertEqual(self.call("quote.history")["quotes"], [])


class SharedBridgeTest(TempDirMixin):
    """桌面模式：主控台 Bridge 擁有伺服器，兩個客戶端 Bridge 附加在同一台伺服器上。"""

    def setUp(self):
        super().setUp()
        self.server_bridge = Bridge(AppPaths.in_directory(self._dir))
        started = self.server_bridge.dispatch("server.start", {"port": 0, "host": "127.0.0.1"})
        self.assertTrue(started["ok"], started)
        self.port = started["port"]
        self.clients = [self._attach("客戶 A"), self._attach("客戶 B")]

    def tearDown(self):
        for client in self.clients:
            client.shutdown()
        self.server_bridge.shutdown()
        super().tearDown()

    def _attach(self, name):
        return Bridge(
            paths=self.server_bridge.paths,
            database=self.server_bridge.db,
            server=self.server_bridge.server,
            default_name=name,
        )

    def connect(self, bridge, name):
        result = bridge.dispatch("client.connect", {"host": "127.0.0.1", "port": self.port, "name": name})
        self.assertTrue(result["ok"], result)
        return result

    def wait_for(self, bridge, kind, timeout=3.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            for message in bridge.dispatch("client.messages", {"since": 0})["messages"]:
                if message.get("type") == kind:
                    return message
            time.sleep(0.03)
        self.fail(f"等不到 {kind}：{bridge.dispatch('client.messages', {'since': 0})['messages']}")

    def test_default_name_before_connect(self):
        self.assertEqual(self.clients[0].dispatch("client.status")["client"]["name"], "客戶 A")
        self.assertFalse(self.clients[1].dispatch("client.status")["client"]["connected"])

    def test_two_clients_share_server_but_keep_own_connection(self):
        self.connect(self.clients[0], "客戶 A")
        self.connect(self.clients[1], "客戶 B")
        self.assertEqual(self.wait_for(self.clients[0], "joined")["name"], "客戶 A")
        self.assertEqual(self.wait_for(self.clients[1], "joined")["name"], "客戶 B")
        status = self.server_bridge.dispatch("server.status")["status"]
        self.assertEqual(status["online"], 2)
        self.assertEqual({session["name"] for session in status["sessions"]}, {"客戶 A", "客戶 B"})

    def test_chat_broadcasts_between_clients(self):
        self.connect(self.clients[0], "客戶 A")
        self.connect(self.clients[1], "客戶 B")
        self.wait_for(self.clients[0], "joined")
        self.wait_for(self.clients[1], "joined")
        self.assertTrue(self.clients[0].dispatch("client.send", {"text": "大家安安"})["ok"])
        message = self.wait_for(self.clients[1], "chat")
        self.assertEqual(message["from"], "客戶 A")
        self.assertEqual(message["text"], "大家安安")

    def test_ask_broadcasts_between_clients(self):
        self.connect(self.clients[0], "客戶 A")
        self.connect(self.clients[1], "客戶 B")
        self.wait_for(self.clients[1], "joined")
        self.assertTrue(self.clients[0].dispatch("client.ask", {"question": "基礎版多少錢？"})["ok"])
        message = self.wait_for(self.clients[1], "answer")
        self.assertEqual(message["from"], "客戶 A")
        self.assertEqual(message["status"], "success")
        self.assertIn("3,000", message["answer"])

    def test_disconnect_one_client_keeps_other_connected(self):
        self.connect(self.clients[0], "客戶 A")
        self.connect(self.clients[1], "客戶 B")
        self.wait_for(self.clients[1], "joined")
        self.clients[0].dispatch("client.disconnect")
        self.assertFalse(self.clients[0].dispatch("client.status")["client"]["connected"])
        self.assertTrue(self.clients[1].dispatch("client.status")["client"]["connected"])
        self.assertTrue(self.clients[1].dispatch("client.send", {"text": "還有人在嗎"})["ok"])
        self.wait_for(self.clients[1], "chat")

    def test_client_shutdown_keeps_shared_server_running(self):
        self.clients[0].shutdown()
        self.assertTrue(self.server_bridge.dispatch("server.status")["status"]["running"])


if __name__ == "__main__":
    unittest.main()
