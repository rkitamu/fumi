"""クライアント: サーバーへ要求を送る。つながらなければサーバーを裏で起動する。"""

import json
import os
import socket
import subprocess
import sys
import time

from . import store

ENTRY = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "fumi")


class ClientError(Exception):
    pass


def send(req):
    """要求を送って応答を返す。つながらなければ None。"""
    info = store.read_json(store.path("server.json"))
    if not info:
        return None
    try:
        with socket.create_connection(("127.0.0.1", info["port"]), timeout=2) as s:
            s.sendall(json.dumps({**req, "token": info["token"]}).encode() + b"\n")
            return json.loads(s.makefile("rb").readline())
    except (OSError, ValueError):
        return None


def spawn_server():
    if os.name == "nt":
        flags = {"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW}
    else:
        flags = {"start_new_session": True}
    devnull = subprocess.DEVNULL
    subprocess.Popen([sys.executable, ENTRY, "serve"], stdin=devnull, stdout=devnull, stderr=devnull, **flags)


def request(op, autostart=True, **args):
    req = {"op": op, **args}
    resp = send(req)
    # 止まりかけのサーバーがロックを持っていると新しいサーバーは退くので、1 秒ごとに起動し直す
    deadline = time.monotonic() + 5
    while resp is None and autostart and time.monotonic() < deadline:
        spawn_server()
        for _ in range(20):
            time.sleep(0.05)
            resp = send(req)
            if resp is not None:
                break
    if resp is None:
        if not autostart:
            return None
        raise ClientError("サーバーにつながりません")
    if not resp["ok"]:
        raise ClientError(resp["error"])
    return resp
