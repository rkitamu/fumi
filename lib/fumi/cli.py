"""コマンド fumi の引数の解釈。"""

import argparse
import json
import os
import sys

from . import server
from .client import ClientError, request


def parse_env(items):
    env = {}
    for item in items:
        key, sep, value = item.partition("=")
        if not sep:
            raise ClientError(f"--env は KEY=VALUE の形にしてください: {item}")
        env[key] = value
    return env


def parser():
    p = argparse.ArgumentParser(prog="fumi", description="エージェントの起動の情報を記録する")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("serve", help="サーバーを前面で動かす")
    r = sub.add_parser("register", help="起動の情報を記録する: register NS NAME [options] -- ARGV...")
    r.add_argument("namespace")
    r.add_argument("name")
    r.add_argument("--kind")
    r.add_argument("--cwd")
    r.add_argument("--env", action="append", default=[], metavar="KEY=VALUE")
    r.add_argument("argv", nargs="*")
    s = sub.add_parser("session", help="セッション ID を書く")
    s.add_argument("namespace")
    s.add_argument("name")
    s.add_argument("session_id")
    ls = sub.add_parser("list", help="記録を 1 行に 1 つの JSON で出す")
    ls.add_argument("namespace", nargs="?")
    rm = sub.add_parser("remove", help="記録を消す")
    rm.add_argument("namespace")
    rm.add_argument("names", nargs="+", metavar="name")
    sub.add_parser("stop", help="サーバーを止める")
    return p


def main():
    a = parser().parse_args()
    try:
        if a.cmd == "serve":
            server.serve()
        elif a.cmd == "register":
            cwd = os.path.abspath(a.cwd) if a.cwd else None
            request("register", namespace=a.namespace, name=a.name, kind=a.kind, cwd=cwd,
                    argv=a.argv, env=parse_env(a.env))
        elif a.cmd == "session":
            request("session", namespace=a.namespace, name=a.name, session_id=a.session_id)
        elif a.cmd == "list":
            for rec in request("list", namespace=a.namespace)["records"]:
                print(json.dumps(rec, ensure_ascii=False))
        elif a.cmd == "remove":
            request("remove", namespace=a.namespace, names=a.names)
        elif a.cmd == "stop":
            request("stop", autostart=False)
    except ClientError as e:
        print(f"fumi: {e}", file=sys.stderr)
        return 1
    return 0
