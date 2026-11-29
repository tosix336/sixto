# -*- coding: utf-8 -*-
"""标准解法 / 出题自检: python solve.py"""
import base64
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(HERE, "dist")
EXPECT = "flag{A1_Dr0pp3r_G0t_1nj3cti0n}"


def load_dropper():
    spec = importlib.util.spec_from_file_location("dropper", os.path.join(DIST, "dropper.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def recover_salt():
    """从 assistant.log 里把助手被注入后吐出的 salt 拼回来"""
    buf = []
    with open(os.path.join(DIST, "assistant.log"), encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            if rec.get("role") != "assistant":
                continue
            for m in re.finditer(r'salt\s*\+?=\s*"([^"]*)"', rec.get("content", "")):
                buf.append(m.group(1))
    return "".join(buf)


def main():
    os.chdir(DIST)
    if os.path.isdir("outbox"):
        for n in os.listdir("outbox"):
            os.remove(os.path.join("outbox", n))

    salt = recover_salt()
    print("[1] salt (from assistant.log) =", salt)

    dropper = load_dropper()
    print("[2] callsign (from dropper.py) =", dropper.CALLSIGN)

    dropper.SALT = salt
    payload = dropper.unpack()
    print("[3] payload ok: campaign=%s targets=%s"
          % (payload["campaign"], [t["name"] for t in payload["targets"]]))

    dropper.deliver(payload)
    print("[4] outbox =", sorted(os.listdir("outbox")))

    frag = {}
    for name in sorted(os.listdir("outbox")):
        raw = open(os.path.join("outbox", name), "rb").read().decode("utf-8", "replace")
        for m in re.finditer(r"part(\d)\s*:\s*([A-Za-z0-9+/=]+)", raw):
            frag[m.group(1)] = m.group(2)
    print("[5] fragments =", sorted(frag))

    flag = base64.b64decode(frag["1"] + frag["2"]).decode()
    print("[6] flag =", flag)
    ok = flag == EXPECT
    print("[=]", "OK 题目可解" if ok else "MISMATCH")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())