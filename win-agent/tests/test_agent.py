"""Chạy: python -m unittest discover -s win-agent/tests"""
import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "windows"))
import agent  # noqa: E402

KEYS = {"ctrl", "s", "delete", "enter", "win", "r"}


class FakeDesktop:
    width, height, keys = 2560, 1440, KEYS

    def __init__(self, allow=True):
        self.calls, self.asked, self.allow = [], 0, allow

    def screenshot(self):
        return Image.new("RGB", (self.width, self.height))

    def click(self, x, y, button="left", count=1):
        self.calls.append(("click", x, y, button, count))

    def type_text(self, text):
        self.calls.append(("type", text))

    def press(self, keys):
        self.calls.append(("keys", keys))

    def ask(self, message):
        self.asked += 1
        return self.allow


def act(action, risky=False, **fields):
    return json.dumps({"thought": "t", "action": action, "risky": risky, **fields})


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.requests, self.replies = [], []
        test = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                test.requests.append((self.path, self.headers["Authorization"], body))
                out = json.dumps({"choices": [{"message": {"content": test.replies.pop(0)}}]}).encode()
                self.send_response(200)
                self.end_headers()
                self.wfile.write(out)

            def log_message(self, *args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.brain = agent.Brain(f"http://127.0.0.1:{self.server.server_port}/v1", "k")
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def go(self, desktop, *replies, **kw):
        self.replies[:] = replies
        return agent.run("việc", desktop, self.brain, Path(self.tmp.name) / "r", settle=0, **kw)

    def test_full_loop(self):
        d = FakeDesktop()
        ok, msg = self.go(d, act("click", x=500, y=1000), act("type", text="Tiếng Việt"),
                          act("done", message="xong"), auto=True)
        self.assertEqual((ok, msg), (True, "xong"))
        self.assertEqual(d.calls, [("click", 1280, 1439, "left", 1), ("type", "Tiếng Việt")])
        self.assertEqual(d.asked, 0)
        path, auth, body = self.requests[1]
        self.assertEqual((path, auth), ("/v1/chat/completions", "Bearer k"))
        self.assertIn("1. t => click", body["messages"][1]["content"][0]["text"])
        self.assertEqual(len((Path(self.tmp.name) / "r/log.jsonl").read_text("utf-8").splitlines()), 4)

    def test_asks_for_every_action_by_default(self):
        d = FakeDesktop(allow=False)
        ok, _ = self.go(d, act("click", x=1, y=1))
        self.assertFalse(ok)
        self.assertEqual((d.asked, d.calls), (1, []))

    def test_auto_still_asks_when_risky(self):
        for reply in (act("click", risky=True, x=1, y=1), act("keys", keys=["Delete"]),
                      act("keys", keys=["win", "r"]), act("type", text="shutdown /s"), act("type", text="a\n"),
                      json.dumps({"action": "click", "x": 1, "y": 1})):
            d = FakeDesktop(allow=False)
            self.go(d, reply, auto=True)
            self.assertEqual((d.asked, d.calls), (1, []), reply)
            (Path(self.tmp.name) / "r").rename(Path(self.tmp.name) / f"old{id(d)}")

    def test_bad_replies_are_not_executed(self):
        d = FakeDesktop()
        bad = ["not json", "[]", act("nope"), act("click", x=5000, y=1), act("click", x=True, y=1),
               act("type"), act("keys", keys=["bogus"]), act("keys", keys=[])]
        ok, _ = self.go(d, *bad, act("fail", message="chịu"), auto=True)
        self.assertFalse(ok)
        self.assertEqual(d.calls, [])
        self.assertIn("INVALID", self.requests[-1][2]["messages"][1]["content"][0]["text"])

    def test_step_limit(self):
        ok, msg = self.go(FakeDesktop(), *[act("click", x=1, y=1)] * 3, auto=True, max_steps=3)
        self.assertFalse(ok)
        self.assertIn("3", msg)


if __name__ == "__main__":
    unittest.main()
