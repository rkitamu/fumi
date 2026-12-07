"""常駐サーバー: 127.0.0.1 で待ち、1 行 1 JSON の要求に答える。"""

import hmac
import json
import os
import secrets
import socket
import time

from . import store


class RequestError(Exception):
    pass


def is_str(v):
    return isinstance(v, str) and v != ""


def is_opt_str(v):
    return v is None or isinstance(v, str)


def is_str_list(v):
    return isinstance(v, list) and all(isinstance(x, str) for x in v)


def is_str_map(v):
    return isinstance(v, dict) and all(isinstance(x, str) for x in v.values())


class Server:
    def __init__(self):
        self.state_file = store.path("state.json")
        saved = store.read_json(self.state_file) or {"records": []}
        self.records = {(r["namespace"], r["name"]): r for r in saved["records"]}
        self.token = secrets.token_hex(32)
        self.stopping = False

    def save(self):
        store.write_json(self.state_file, {"records": self.sorted_records()})

    def sorted_records(self, namespace=None):
        recs = [r for r in self.records.values() if namespace in (None, r["namespace"])]
        return sorted(recs, key=lambda r: (r["namespace"], r["name"]))

    # ── op ごとの処理 ──

    def op_register(self, namespace, name, kind, cwd, argv, env):
        self.records[(namespace, name)] = {
            "namespace": namespace,
            "name": name,
            "kind": kind,
            "cwd": cwd,
            "argv": argv,
            "env": env,
            "session_id": None,
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        }
        self.save()
        return {}

    def op_session(self, namespace, name, session_id):
        rec = self.records.get((namespace, name))
        if rec is None:
            raise RequestError(f"記録がありません: {namespace} {name}")
        rec["session_id"] = session_id
        rec["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        self.save()
        return {}

    def op_list(self, namespace):
        return {"records": self.sorted_records(namespace)}

    def op_remove(self, namespace, names):
        for name in names:
            self.records.pop((namespace, name), None)
        self.save()
        return {}

    def op_stop(self):
        self.stopping = True
        return {}

    OPS = {
        "register": (op_register, {"namespace": is_str, "name": is_str, "kind": is_opt_str,
                                "cwd": is_opt_str, "argv": is_str_list, "env": is_str_map}),
        "session": (op_session, {"namespace": is_str, "name": is_str, "session_id": is_str}),
        "list": (op_list, {"namespace": is_opt_str}),
        "remove": (op_remove, {"namespace": is_str, "names": is_str_list}),
        "stop": (op_stop, {}),
    }

    def handle(self, req):
        if not hmac.compare_digest(str(req.get("token")), self.token):
            raise RequestError("トークンが合いません")
        if req.get("op") not in self.OPS:
            raise RequestError(f"知らない op です: {req.get('op')}")
        func, schema = self.OPS[req["op"]]
        args = {key: req.get(key) for key in schema}
        bad = [key for key, valid in schema.items() if not valid(args[key])]
        if bad:
            raise RequestError(f"引数が不正です: {', '.join(bad)}")
        return func(self, **args)

    def answer(self, conn):
        with conn:
            conn.settimeout(5)
            try:
                try:
                    req = json.loads(conn.makefile("rb").readline())
                    resp = {"ok": True, **self.handle(req)}
                except (ValueError, AttributeError):
                    resp = {"ok": False, "error": "要求が JSON のオブジェクトではありません"}
                except RequestError as e:
                    resp = {"ok": False, "error": str(e)}
                conn.sendall(json.dumps(resp, ensure_ascii=False).encode() + b"\n")
            except OSError:
                pass

    def run(self, sock):
        sock.settimeout(0.5)
        while not self.stopping:
            try:
                conn, _ = sock.accept()
            except OSError:
                continue
            self.answer(conn)


def try_lock(f):
    """f に排他ロックを取る。プロセスが終わると外れる。"""
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def serve():
    """サーバーを動かす。ほかのサーバーが動いていれば何もしない。"""
    with open(store.path("server.lock"), "w") as lock:
        if not try_lock(lock):
            return
        server = Server()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            sock.listen()
            store.write_json(store.path("server.json"), {"port": sock.getsockname()[1], "token": server.token})
            server.run(sock)
        os.unlink(store.path("server.json"))
