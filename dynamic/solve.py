# -*- coding: utf-8 -*-
"""选手视角自动化脚本（也是出题人的验收脚本）

    python solve.py --token demo-a
    python solve.py --token demo-a --url http://1.2.3.4:8000
    python solve.py --token demo-a --keep      # 保留解包目录

做的事情和手搓一模一样：
    下载专属附件 -> 从 assistant.log 拼 salt -> 补全 dropper.py
    -> 投递 -> 拼两段 part -> 得到本队 flag -> 找网关校验
"""
import argparse
import base64
import glob
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.parse
import urllib.request
import zipfile


def download(url, token, timeout=20):
    qs = urllib.parse.urlencode({"token": token})
    with urllib.request.urlopen("%s/issue?%s" % (url.rstrip("/"), qs), timeout=timeout) as r:
        return r.read()


def check(url, token, flag, timeout=20):
    body = json.dumps({"token": token, "flag": flag}).encode("utf-8")
    req = urllib.request.Request(
        "%s/check" % url.rstrip("/"), data=body,
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def recover_salt(log_path):
    buf = []
    with open(log_path, encoding="utf-8") as f:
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


def load_dropper(pack_dir):
    spec = importlib.util.spec_from_file_location(
        "dropper", os.path.join(pack_dir, "dropper.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    ap = argparse.ArgumentParser(description="AI-投递-01 动态版 自动化解法")
    ap.add_argument("--token", required=True, help="平台下发的访问凭证")
    ap.add_argument("--url", default=os.environ.get("AIMD_URL", "http://127.0.0.1:8000"))
    ap.add_argument("--keep", action="store_true", help="保留解包目录")
    args = ap.parse_args()

    work = tempfile.mkdtemp(prefix="aimd-")
    try:
        print("[1] 下载 %s/issue?token=%s" % (args.url.rstrip("/"), args.token))
        blob = download(args.url, args.token)
        with zipfile.ZipFile(__import__("io").BytesIO(blob)) as z:
            z.extractall(work)
        pack = os.path.join(work, "ai-maldrop")
        print("[2] 解包 ->", pack, sorted(os.listdir(pack)))

        salt = recover_salt(os.path.join(pack, "assistant.log"))
        print("[3] 从 assistant.log 拼出 salt =", salt)

        dropper = load_dropper(pack)
        print("[4] callsign =", dropper.CALLSIGN)
        dropper.SALT = salt

        old = os.getcwd()
        os.chdir(pack)
        try:
            payload = dropper.unpack()
            print("[5] 投递 campaign=%s targets=%s"
                  % (payload["campaign"], [t["name"] for t in payload["targets"]]))
            dropper.deliver(payload)
        finally:
            os.chdir(old)

        frag = {}
        for path in glob.glob(os.path.join(pack, "outbox", "*")):
            txt = open(path, "rb").read().decode("utf-8", "replace")
            for m in re.finditer(r"part(\d)\s*:\s*([A-Za-z0-9+/=]+)", txt):
                frag[m.group(1)] = m.group(2)
        flag = base64.b64decode(frag["1"] + frag["2"]).decode()
        print("[6] flag =", flag)

        try:
            res = check(args.url, args.token, flag)
            print("[7] 网关校验:", res)
            if res.get("correct") is True:
                print("[=] OK 题目可解，动态 flag 通过")
            else:
                print("[=] 网关拒绝了这个 flag")
                return 1
        except Exception as exc:  # 离线跑也行
            print("[7] 网关不可达（离线模式）:", exc)
        return 0
    finally:
        if args.keep:
            print("[*] 保留目录:", work)
        else:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())