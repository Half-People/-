"""效能測試：循序查詢、並發查詢、報價產生。

單獨跑：python -m tools.benchmark
tools/metrics.py 也會呼叫 run_benchmark() 把數字寫進 metrics.json。
"""

import logging
import socket
import tempfile
import threading
import time
from pathlib import Path

from quotesys.transport.protocol import MessageReader, encode_message
from quotesys.transport.server import QuoteServer

ROOT = Path(__file__).resolve().parent.parent
SEED = ROOT / "data" / "questions.json"


def connect(port, name):
    sock = socket.create_connection(("127.0.0.1", port), timeout=10)
    reader = MessageReader(sock)
    reader.read()  # welcome
    sock.sendall(encode_message({"type": "join", "name": name}))
    while True:
        message = reader.read()
        if message["type"] == "joined":
            return sock, reader


def request(sock, reader, payload, expected, sender=None):
    sock.sendall(encode_message(payload))
    while True:
        message = reader.read()
        if message["type"] not in expected:
            continue
        # 提問與回答現在會廣播給所有人，並列測試時要忽略別人的 answer。
        if sender is not None and message.get("from") not in (None, sender):
            continue
        return message


def run_benchmark(sequential=500, clients=20, per_client=50, quotes=200):
    logging.getLogger("quotesys.server").setLevel(logging.CRITICAL)
    tmp = tempfile.TemporaryDirectory()
    server = QuoteServer(("127.0.0.1", 0), Path(tmp.name) / "bench.db", SEED)
    port = server.start()
    result = {}
    try:
        sock, reader = connect(port, "bench")

        started = time.perf_counter()
        for _ in range(sequential):
            request(sock, reader, {"type": "ask", "question": "企業官網要多少錢？"}, {"answer"}, sender="bench")
        seconds = time.perf_counter() - started
        result["sequential"] = {
            "count": sequential,
            "seconds": round(seconds, 3),
            "ms_each": round(seconds / sequential * 1000, 2),
            "per_second": round(sequential / seconds, 0),
        }

        def worker(index, results):
            name = f"bench-{index}"
            worker_sock, worker_reader = connect(port, name)
            started_at = time.perf_counter()
            for _ in range(per_client):
                request(worker_sock, worker_reader, {"type": "ask", "question": "標準版多少錢？"}, {"answer"}, sender=name)
            results[index] = time.perf_counter() - started_at
            worker_sock.close()

        results = {}
        started = time.perf_counter()
        threads = [threading.Thread(target=worker, args=(index, results)) for index in range(clients)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        seconds = time.perf_counter() - started
        total = clients * per_client
        result["concurrent"] = {
            "clients": clients,
            "per_client": per_client,
            "total": total,
            "seconds": round(seconds, 3),
            "per_second": round(total / seconds, 0),
        }

        spec = {"base": "std", "types": ["corporate"], "options": ["seo", "form"], "host_years": 1}
        started = time.perf_counter()
        for _ in range(quotes):
            request(sock, reader, {"type": "quote", "spec": spec}, {"quote"})
        seconds = time.perf_counter() - started
        result["quote"] = {
            "count": quotes,
            "seconds": round(seconds, 3),
            "ms_each": round(seconds / quotes * 1000, 2),
        }
        sock.close()
    finally:
        logging.getLogger("quotesys.server").setLevel(logging.INFO)
        server.stop()
        tmp.cleanup()
    return result


def main():
    result = run_benchmark()
    seq, con, quo = result["sequential"], result["concurrent"], result["quote"]
    print(f"循序查詢：{seq['count']} 次，總計 {seq['seconds']} s，平均 {seq['ms_each']} ms/次（{seq['per_second']:.0f} 次/秒）")
    print(
        f"並發查詢：{con['clients']} 個客戶端 × {con['per_client']} 次（共 {con['total']} 次），"
        f"總計 {con['seconds']} s，吞吐量 {con['per_second']:.0f} 次/秒"
    )
    print(f"報價產生：{quo['count']} 次（含 SQLite 寫入），總計 {quo['seconds']} s，平均 {quo['ms_each']} ms/次")


if __name__ == "__main__":
    main()
