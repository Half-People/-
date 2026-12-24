"""TCP 伺服器測試：連線、改名、聊天、提問、報價、指令與廣播。"""

import time
import unittest

from tests.support import ServerTestCase, call, decode_message, encode_message  # noqa: F401


class ConnectTest(ServerTestCase):
    def test_welcome_is_sent(self):
        client = self.connect("小明")
        self.assertEqual(client["welcome"]["type"], "welcome")
        self.assertEqual(client["welcome"]["protocol"], "NDJSON/1.0")
        self.assertIn("client_id", client["welcome"])

    def test_join_assigns_name(self):
        client = self.connect("小明")
        self.assertEqual(client["joined"]["name"], "小明")

    def test_duplicate_name_gets_suffix(self):
        self.connect("小明")
        second = self.connect("小明")
        self.assertEqual(second["joined"]["name"], "小明#2")

    def test_invalid_name_is_rejected(self):
        client = self.connect("小明")
        call(client, {"type": "join", "name": "   "})
        message = self.read_until(client["reader"], "error")
        self.assertEqual(message["code"], "invalid_name")

    def test_server_status_counts_online(self):
        self.connect("小明")
        self.connect("小華")
        self.assertEqual(self.server.status()["online"], 2)

    def test_disconnect_updates_status(self):
        client = self.connect("小明")
        client["sock"].close()
        for _ in range(30):
            if self.server.status()["online"] == 0:
                break
            time.sleep(0.05)
        self.assertEqual(self.server.status()["online"], 0)


class ChatTest(ServerTestCase):
    def test_chat_is_broadcast(self):
        first = self.connect("甲")
        second = self.connect("乙")
        call(first, {"type": "chat", "text": "大家好"})
        message = self.read_until(second["reader"], "chat")
        self.assertEqual(message["from"], "甲")
        self.assertEqual(message["text"], "大家好")

    def test_join_is_broadcast(self):
        first = self.connect("甲")
        self.connect("乙")
        message = self.read_until(first["reader"], "system")
        self.assertIn("乙 加入討論室", message["text"])

    def test_sender_receives_own_message(self):
        client = self.connect("甲")
        call(client, {"type": "chat", "text": "自己"})
        self.assertEqual(self.read_until(client["reader"], "chat")["text"], "自己")

    def test_empty_chat_is_rejected(self):
        client = self.connect()
        call(client, {"type": "chat", "text": "  "})
        self.assertEqual(self.read_until(client["reader"], "error")["code"], "invalid_chat")

    def test_long_chat_is_rejected(self):
        client = self.connect()
        call(client, {"type": "chat", "text": "x" * 1001})
        self.assertEqual(self.read_until(client["reader"], "error")["code"], "invalid_chat")

    def test_chat_is_persisted(self):
        client = self.connect("甲")
        call(client, {"type": "chat", "text": "保存我"})
        self.read_until(client["reader"], "chat")
        self.assertEqual(self.server.db.recent_chat(1)[-1]["text"], "保存我")


class AskTest(ServerTestCase):
    def test_known_question_gets_answer(self):
        client = self.connect()
        call(client, {"type": "ask", "question": "基礎版多少錢？"})
        message = self.read_until(client["reader"], "answer")
        self.assertEqual(message["status"], "success")
        self.assertIn("3,000", message["answer"])

    def test_unknown_question_gets_suggestions(self):
        client = self.connect()
        call(client, {"type": "ask", "question": "基礎方案大概多少"})
        message = self.read_until(client["reader"], "answer")
        self.assertIn(message["status"], ("success", "not_found"))

    def test_really_unknown_question(self):
        client = self.connect()
        call(client, {"type": "ask", "question": "你們有賣潛水艇嗎"})
        message = self.read_until(client["reader"], "answer")
        self.assertEqual(message["status"], "not_found")
        self.assertIn("message", message)

    def test_empty_question_is_rejected(self):
        client = self.connect()
        call(client, {"type": "ask", "question": ""})
        self.assertEqual(self.read_until(client["reader"], "error")["code"], "invalid_question")

    def test_long_question_is_rejected(self):
        client = self.connect()
        call(client, {"type": "ask", "question": "問" * 501})
        self.assertEqual(self.read_until(client["reader"], "error")["code"], "invalid_question")

    def test_question_and_answer_are_broadcast(self):
        asker = self.connect("甲")
        other = self.connect("乙")
        call(asker, {"type": "ask", "question": "基礎版多少錢？"})
        for client in (asker, other):
            message = self.read_until(client["reader"], "answer")
            self.assertEqual(message["from"], "甲")
            self.assertEqual(message["question"], "基礎版多少錢？")
            self.assertEqual(message["status"], "success")
            self.assertIn("3,000", message["answer"])

    def test_unknown_question_is_broadcast(self):
        asker = self.connect("甲")
        other = self.connect("乙")
        call(asker, {"type": "ask", "question": "你們有賣潛水艇嗎"})
        message = self.read_until(other["reader"], "answer")
        self.assertEqual(message["from"], "甲")
        self.assertEqual(message["status"], "not_found")


class QuoteTest(ServerTestCase):
    SPEC = {"base": "std", "types": ["corporate"], "host_years": 1}

    def test_quote_is_broadcast(self):
        first = self.connect("甲")
        second = self.connect("乙")
        call(first, {"type": "quote", "spec": self.SPEC})
        message = self.read_until(second["reader"], "quote")
        self.assertEqual(message["from"], "甲")
        self.assertGreater(message["quote_id"], 0)
        self.assertEqual(message["quote"]["base"]["code"], "std")

    def test_quote_is_persisted(self):
        client = self.connect("甲")
        call(client, {"type": "quote", "spec": self.SPEC})
        message = self.read_until(client["reader"], "quote")
        stored = self.server.db.get_quote(message["quote_id"])
        self.assertIsNotNone(stored)
        self.assertEqual(stored["client"], "甲")

    def test_quote_ids_increase(self):
        client = self.connect()
        call(client, {"type": "quote", "spec": self.SPEC})
        first = self.read_until(client["reader"], "quote")["quote_id"]
        call(client, {"type": "quote", "spec": self.SPEC})
        second = self.read_until(client["reader"], "quote")["quote_id"]
        self.assertGreater(second, first)

    def test_invalid_spec_returns_problems(self):
        client = self.connect()
        call(client, {"type": "quote", "spec": {"base": "basic", "types": ["ecommerce"]}})
        message = self.read_until(client["reader"], "error")
        self.assertEqual(message["code"], "quote_invalid")
        self.assertTrue(message["problems"])

    def test_spec_must_be_object(self):
        client = self.connect()
        call(client, {"type": "quote", "spec": "basic"})
        self.assertEqual(self.read_until(client["reader"], "error")["code"], "invalid_spec")

    def test_quote_total_matches_engine(self):
        from quotesys.domain import build_quote

        client = self.connect()
        call(client, {"type": "quote", "spec": self.SPEC})
        message = self.read_until(client["reader"], "quote")
        self.assertEqual(message["quote"]["first_period_total"], build_quote(self.SPEC)["first_period_total"])


class CommandTest(ServerTestCase):
    def command(self, client, name):
        call(client, {"type": "command", "name": name})
        return self.read_until(client["reader"], "system")

    def test_help(self):
        client = self.connect()
        message = self.command(client, "help")
        self.assertIn("!stats", message["text"])

    def test_stats(self):
        client = self.connect()
        message = self.command(client, "stats")
        self.assertIn("線上使用者", message["text"])

    def test_who(self):
        self.connect("甲")
        client = self.connect("乙")
        message = self.command(client, "who")
        self.assertIn("甲", message["text"])

    def test_list(self):
        client = self.connect()
        message = self.command(client, "list")
        self.assertIn("共 34 筆", message["text"])

    def test_top(self):
        client = self.connect()
        call(client, {"type": "ask", "question": "基礎版多少錢？"})
        self.read_until(client["reader"], "answer")
        message = self.command(client, "top")
        self.assertIn("基礎版", message["text"])

    def test_history(self):
        client = self.connect()
        call(client, {"type": "quote", "spec": {"base": "std", "types": ["personal"]}})
        self.read_until(client["reader"], "quote")
        message = self.command(client, "history")
        self.assertIn("最近報價", message["text"])

    def test_unknown_command(self):
        client = self.connect()
        message = self.command(client, "nope")
        self.assertIn("未知指令", message["text"])

    def test_bang_prefix_in_chat(self):
        client = self.connect()
        call(client, {"type": "chat", "text": "!stats"})
        message = self.read_until(client["reader"], "system")
        self.assertIn("線上使用者", message["text"])


class SessionTest(ServerTestCase):
    def test_ping(self):
        client = self.connect()
        call(client, {"type": "ping"})
        self.assertEqual(self.read_until(client["reader"], "pong")["type"], "pong")

    def test_unknown_type(self):
        client = self.connect()
        call(client, {"type": "dance"})
        self.assertEqual(self.read_until(client["reader"], "error")["code"], "unknown_type")

    def test_broken_json_closes_connection(self):
        client = self.connect()
        client["sock"].sendall(b"{broken}\n")
        message = self.read_until(client["reader"], "error")
        self.assertEqual(message["code"], "bad_json")

    def test_status_contains_sessions(self):
        self.connect("小明")
        status = self.server.status()
        self.assertEqual(status["sessions"][0]["name"], "小明")
        self.assertIn("connected_at", status["sessions"][0])

    def test_stop_is_idempotent(self):
        self.server.stop()
        self.server.stop()
        self.assertFalse(self.server.running)

    def test_port_is_assigned(self):
        self.assertGreater(self.port, 0)

    def test_log_buffer_records_lines(self):
        self.connect("小明")
        self.assertTrue(self.server.recent_log(50))

    def test_restart_after_stop(self):
        self.server.stop()
        port = self.server.start()
        self.assertGreater(port, 0)


class LoggingTest(ServerTestCase):
    def test_configure_logging_writes_file(self):
        from quotesys.transport.server import configure_logging

        log_path = self._dir / "server.log"
        logger = configure_logging(str(log_path))
        logger.info("測試訊息")
        for handler in list(logger.handlers):
            handler.flush()
        self.assertIn("測試訊息", log_path.read_text(encoding="utf-8"))
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            handler.close()


if __name__ == "__main__":
    unittest.main()
