import json
import os
import socket
import stat
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

FUMI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fumi")


class FumiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = {**os.environ, "FUMI_STATE_DIR": self.tmp.name}

    def tearDown(self):
        self.fumi("stop")
        self.tmp.cleanup()

    def fumi(self, *args):
        return subprocess.run(
            [sys.executable, FUMI, *args], env=self.env, capture_output=True, text=True, timeout=30
        )

    def ok(self, *args):
        p = self.fumi(*args)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def server_info(self):
        with open(os.path.join(self.tmp.name, "server.json")) as f:
            return json.load(f)

    def raw(self, line):
        info = self.server_info()
        with socket.create_connection(("127.0.0.1", info["port"]), timeout=5) as s:
            s.sendall(line.encode() + b"\n")
            return json.loads(s.makefile("rb").readline())

    def test_register_get_session_list_remove(self):
        self.ok("register", "ns1", "a", "--kind", "claude", "--cwd", self.tmp.name,
                "--env", "X=1", "--env", "Y=a=b", "--meta", "ws=w1", "--", "claude", "--model", "opus")
        rec = json.loads(self.ok("get", "ns1", "a"))
        self.assertEqual(rec["argv"], ["claude", "--model", "opus"])
        self.assertEqual(rec["env"], {"X": "1", "Y": "a=b"})
        self.assertEqual(rec["meta"], {"ws": "w1"})
        self.assertEqual(rec["kind"], "claude")
        self.assertEqual(rec["cwd"], self.tmp.name)
        self.assertIsNone(rec["session_id"])

        self.ok("session", "ns1", "a", "sid-1")
        self.assertEqual(json.loads(self.ok("get", "ns1", "a"))["session_id"], "sid-1")

        self.ok("register", "ns1", "b", "--", "x")
        self.ok("register", "ns2", "a", "--", "y")
        names = [(r["namespace"], r["name"]) for r in map(json.loads, self.ok("list").splitlines())]
        self.assertEqual(names, [("ns1", "a"), ("ns1", "b"), ("ns2", "a")])
        names = [r["name"] for r in map(json.loads, self.ok("list", "ns1").splitlines())]
        self.assertEqual(names, ["a", "b"])

        self.ok("remove", "ns1", "a", "b", "missing")
        self.assertEqual(self.ok("list", "ns1"), "")
        self.assertEqual(self.ok("list", "ns2").count("\n"), 1)

    def test_missing_record(self):
        p = self.fumi("get", "ns", "none")
        self.assertEqual(p.returncode, 1)
        self.assertIn("記録がありません", p.stderr)
        self.assertEqual(self.fumi("session", "ns", "none", "sid").returncode, 1)

    def test_register_replaces_and_clears_session(self):
        self.ok("register", "ns", "a", "--", "old")
        self.ok("session", "ns", "a", "sid")
        self.ok("register", "ns", "a", "--", "new")
        rec = json.loads(self.ok("get", "ns", "a"))
        self.assertEqual(rec["argv"], ["new"])
        self.assertIsNone(rec["session_id"])

    def test_state_survives_restart(self):
        self.ok("register", "ns", "a", "--", "claude")
        self.ok("session", "ns", "a", "sid")
        port = self.server_info()["port"]
        self.ok("stop")
        rec = json.loads(self.ok("get", "ns", "a"))  # 裏で起動し直す
        self.assertEqual(rec["session_id"], "sid")
        self.assertNotEqual(self.server_info()["port"], port)

    def test_files_are_private(self):
        if os.name == "nt":
            self.skipTest("POSIX の権限だけを確かめる")
        self.ok("register", "ns", "a", "--", "x")
        for name in ("server.json", "state.json"):
            mode = stat.S_IMODE(os.stat(os.path.join(self.tmp.name, name)).st_mode)
            self.assertEqual(mode, 0o600, name)

    def test_wrong_token_is_rejected(self):
        self.ok("list")
        resp = self.raw(json.dumps({"op": "list", "token": "bad"}))
        self.assertEqual(resp, {"ok": False, "error": "トークンが合いません"})
        resp = self.raw(json.dumps({"op": "list"}))
        self.assertFalse(resp["ok"])
        resp = self.raw("not json")
        self.assertFalse(resp["ok"])

    def test_stale_server_file(self):
        # 死んだサーバーの server.json が残っていても、起動し直してつながる
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        with open(os.path.join(self.tmp.name, "server.json"), "w") as f:
            json.dump({"port": port, "token": "x"}, f)
        self.ok("list")
        self.assertNotEqual(self.server_info()["port"], port)

    def test_concurrent_autostart_keeps_one_server(self):
        names = [f"a{i}" for i in range(8)]
        with ThreadPoolExecutor(len(names)) as ex:
            results = list(ex.map(lambda n: self.fumi("register", "ns", n, "--", n), names))
        for p in results:
            self.assertEqual(p.returncode, 0, p.stderr)
        # サーバーが 2 つできていれば、どちらかの記録が欠ける
        got = [json.loads(l)["name"] for l in self.ok("list", "ns").splitlines()]
        self.assertEqual(got, names)

    def test_usage_error(self):
        self.assertEqual(self.fumi("register", "ns").returncode, 2)
        self.assertEqual(self.fumi("register", "ns", "a", "--env", "noequal").returncode, 1)
        self.assertEqual(self.fumi("list", "--", "x").returncode, 2)


if __name__ == "__main__":
    unittest.main()
