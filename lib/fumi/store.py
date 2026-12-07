"""状態のファイルの置き場所と、読み書き。"""

import json
import os
import tempfile


def state_dir():
    d = os.environ.get("FUMI_STATE_DIR") or os.path.join(os.path.expanduser("~"), ".local", "state", "fumi")
    os.makedirs(d, mode=0o700, exist_ok=True)
    return d


def path(name):
    return os.path.join(state_dir(), name)


def read_json(file):
    """file の JSON を返す。無いか壊れていれば None。"""
    try:
        with open(file, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def write_json(file, obj):
    """obj を file へ原子的に書く（権限 600）。"""
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(file))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, file)
    except BaseException:
        os.unlink(tmp)
        raise
