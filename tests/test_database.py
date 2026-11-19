"""資料庫測試：種子資料、問答、報價、討論與統計。"""

import sqlite3
import threading
import unittest

from quotesys.domain import build_quote
from quotesys.storage import Database
from quotesys.storage.database import question_key
from tests.support import TempDirMixin

SPEC = {"base": "std", "types": ["corporate"], "host_years": 1}


class SeedTest(TempDirMixin):
    def setUp(self):
        super().setUp()
        self.db = Database(self._dir / "qa.db")

    def test_seed_loads_all_questions(self):
        self.assertEqual(len(self.db.list_questions()), 34)

    def test_seed_is_idempotent(self):
        again = Database(self._dir / "qa.db")
        self.assertEqual(len(again.list_questions()), 34)

    def test_seed_questions_have_category(self):
        row = self.db.list_questions()[0]
        self.assertEqual(row["category"], "報價")

    def test_wal_mode_enabled(self):
        with sqlite3.connect(self._dir / "qa.db") as conn:
            mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
        self.assertEqual(mode.lower(), "wal")

    def test_missing_seed_file_is_fine(self):
        empty = Database(self._dir / "empty.db", self._dir / "missing.json")
        self.assertEqual(len(empty.list_questions()), 0)


class AnswerTest(TempDirMixin):
    def setUp(self):
        super().setUp()
        self.db = Database(self._dir / "qa.db")

    def test_known_question(self):
        answer = self.db.get_answer("基礎版多少錢？")
        self.assertIn("3,000", answer)

    def test_question_without_question_mark(self):
        self.assertIsNotNone(self.db.get_answer("基礎版多少錢"))

    def test_question_with_spaces(self):
        self.assertIsNotNone(self.db.get_answer("基礎版 多少錢 ？ "))

    def test_unknown_question_returns_none(self):
        self.assertIsNone(self.db.get_answer("你們有賣咖啡嗎"))

    def test_empty_question_returns_none(self):
        self.assertIsNone(self.db.get_answer(""))

    def test_query_count_increases(self):
        self.db.get_answer("基礎版多少錢？")
        self.db.get_answer("基礎版多少錢？")
        row = [item for item in self.db.list_questions() if item["question"] == "基礎版多少錢？"][0]
        self.assertGreaterEqual(row["query_count"], 2)

    def test_question_key_normalization(self):
        self.assertEqual(question_key("  基礎版 多少錢？ "), "基礎版多少錢")
        self.assertEqual(question_key("Basic Plan?"), "basicplan")

    def test_find_similar_returns_matches(self):
        matches = self.db.find_similar("基礎版要多少錢")
        self.assertTrue(matches)

    def test_find_similar_handles_empty(self):
        self.assertEqual(self.db.find_similar(""), [])

    def test_find_similar_respects_limit(self):
        self.assertLessEqual(len(self.db.find_similar("多少錢", limit=2)), 2)


class QuestionManagementTest(TempDirMixin):
    def setUp(self):
        super().setUp()
        self.db = Database(self._dir / "qa.db")

    def add(self, question="新的問題？", answer="新的答案", category="報價"):
        return self.db.add_question(question, answer, category)

    def test_add_returns_id(self):
        self.assertIsInstance(self.add(), int)

    def test_add_then_answer(self):
        self.add()
        self.assertEqual(self.db.get_answer("新的問題？"), "新的答案")

    def test_add_duplicate_updates_answer(self):
        first = self.add()
        second = self.add(answer="更新後的答案")
        self.assertEqual(first, second)
        self.assertEqual(self.db.get_answer("新的問題"), "更新後的答案")

    def test_add_blank_question_raises(self):
        with self.assertRaises(ValueError):
            self.add(question="  ")

    def test_add_blank_answer_raises(self):
        with self.assertRaises(ValueError):
            self.add(answer="")

    def test_delete_question(self):
        question_id = self.add()
        self.assertTrue(self.db.delete_question(question_id))
        self.assertIsNone(self.db.get_answer("新的問題"))

    def test_delete_missing_question_returns_false(self):
        self.assertFalse(self.db.delete_question(999999))

    def test_top_questions_sorted(self):
        self.db.get_answer("基礎版多少錢？")
        self.db.get_answer("基礎版多少錢？")
        self.db.get_answer("標準版多少錢？")
        top = self.db.top_questions(5)
        self.assertEqual(top[0]["question"], "基礎版多少錢？")


class QuoteStorageTest(TempDirMixin):
    def setUp(self):
        super().setUp()
        self.db = Database(self._dir / "qa.db")
        self.quote = build_quote(SPEC)

    def test_save_returns_id(self):
        quote_id = self.db.save_quote("測試員", SPEC, self.quote)
        self.assertGreater(quote_id, 0)

    def test_saved_quote_has_quote_id(self):
        quote_id = self.db.save_quote("測試員", SPEC, self.quote)
        self.assertEqual(self.quote["quote_id"], quote_id)

    def test_get_quote_round_trip(self):
        quote_id = self.db.save_quote("測試員", SPEC, self.quote)
        stored = self.db.get_quote(quote_id)
        self.assertEqual(stored["base"]["code"], "std")
        self.assertEqual(stored["client"], "測試員")
        self.assertEqual(stored["first_period_total"], self.quote["first_period_total"])

    def test_get_missing_quote_returns_none(self):
        self.assertIsNone(self.db.get_quote(999999))

    def test_recent_quotes_newest_first(self):
        first = self.db.save_quote("A", SPEC, build_quote(SPEC))
        second = self.db.save_quote("B", SPEC, build_quote(SPEC))
        rows = self.db.recent_quotes(10)
        self.assertEqual(rows[0]["id"], second)
        self.assertEqual(rows[1]["id"], first)

    def test_recent_quotes_respects_limit(self):
        for _ in range(3):
            self.db.save_quote("A", SPEC, build_quote(SPEC))
        self.assertEqual(len(self.db.recent_quotes(2)), 2)

    def test_total_is_first_period(self):
        quote_id = self.db.save_quote("測試員", SPEC, self.quote)
        row = [item for item in self.db.recent_quotes(5) if item["id"] == quote_id][0]
        self.assertEqual(row["total"], self.quote["first_period_total"])


class ChatStorageTest(TempDirMixin):
    def setUp(self):
        super().setUp()
        self.db = Database(self._dir / "qa.db")

    def test_log_and_read_chat(self):
        self.db.log_chat("甲", "你好")
        rows = self.db.recent_chat(10)
        self.assertEqual(rows[-1]["client"], "甲")
        self.assertEqual(rows[-1]["text"], "你好")

    def test_recent_chat_keeps_order(self):
        for index in range(3):
            self.db.log_chat("甲", f"訊息 {index}")
        texts = [row["text"] for row in self.db.recent_chat(10)]
        self.assertEqual(texts[-3:], ["訊息 0", "訊息 1", "訊息 2"])

    def test_recent_chat_limit(self):
        for index in range(5):
            self.db.log_chat("甲", f"訊息 {index}")
        self.assertEqual(len(self.db.recent_chat(2)), 2)


class StatsTest(TempDirMixin):
    def setUp(self):
        super().setUp()
        self.db = Database(self._dir / "qa.db")

    def test_stats_counts(self):
        self.db.get_answer("基礎版多少錢？")
        self.db.log_chat("甲", "hi")
        self.db.save_quote("甲", SPEC, build_quote(SPEC))
        stats = self.db.stats()
        self.assertEqual(stats["question_count"], 34)
        self.assertEqual(stats["quote_count"], 1)
        self.assertEqual(stats["chat_count"], 1)
        self.assertGreaterEqual(stats["total_queries"], 1)

    def test_stats_include_top(self):
        self.db.get_answer("基礎版多少錢？")
        self.assertTrue(self.db.stats()["top"])


class ConcurrencyTest(TempDirMixin):
    def test_parallel_writes(self):
        db = Database(self._dir / "qa.db")

        def worker(index):
            for step in range(5):
                db.log_chat(f"客戶{index}", f"訊息 {step}")

        threads = [threading.Thread(target=worker, args=(index,)) for index in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(db.stats()["chat_count"], 20)


if __name__ == "__main__":
    unittest.main()
