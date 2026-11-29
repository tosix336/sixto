# -*- coding: utf-8 -*-
"""出题人验收脚本 —— 动态 flag 的四条不变量

    python verify.py                  # 纯离线自检
    python verify.py --url http://127.0.0.1:8000 --token team-1
                                      # 额外联调正在跑的 gateway

不变量:
    1. 不同 token 派生出不同 salt / flag / 投递器密文
    2. A 队的包 + B 队的 salt 解不开（交叉隔离）
    3. CTFd 插件公式与 gateway 生成公式一致
    4. (可选) gateway 发的包解出来 == 期望 flag == /check 判定通过
"""
import argparse
import base64
import hashlib
import hmac
import importlib.util
import io
import json
import os
import re
import secrets
import shutil
import sys
import tempfile
import urllib.parse
import urllib.request
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen  # noqa: E402


def default_master():
    env = (os.environ.get("AIMD_MASTER") or "").strip()
    if env:
        return env
    path = os.environ.get("AIMD_MASTER_FILE") or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "master.key")
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().strip() or gen.DEFAULT_MASTER
    except OSError:
        return gen.DEFAULT_MASTER


def plugin_flag(token, master):
    """与 ctfd_plugin/aimaldrop_dynflag 里的 dyn_flag 完全一致"""
    h = hmac.new(master.encode("utf-8"), ("flag:" + token).encode("utf-8"),
                 hashlib.sha256).hexdigest()
    return "flag{%s}" % h[:24]


def load_dropper(src_bytes, tag):
    td = tempfile.mkdtemp(prefix="verify-%s-" % tag)
    path = os.path.join(td, "dropper.py")
    with open(path, "wb") as f:
        f.write(src_bytes)
    spec = importlib.util.spec_from_file_location("d_" + tag + "_" + str(hash(td)), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod._tmpdir = td
    return mod


def log_salt(log_bytes):
    buf = []
    for line in log_bytes.decode("utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        if rec.get("role") != "assistant":
            continue
        buf.extend(re.findall(r'salt\s*\+?=\s*"([^"]*)"', rec.get("content", "")))
    return "".join(buf)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--master", default=default_master())
    ap.add_argument("--url", default="")
    ap.add_argument("--token", default="team-1")
    args = ap.parse_args()
    m = args.master

    # --- 1. 不同 token -> 不同材料 ---
    fa, flag_a, salt_a = gen.build_pack("team-1", m)
    fb, flag_b, salt_b = gen.build_pack("team-2", m)
    assert flag_a != flag_b, "两队 flag 撞了"
    assert salt_a != salt_b, "两队 salt 撞了"
    assert fa["dropper.py"] != fb["dropper.py"], "两队投递器密文相同"
    assert len(flag_a) % 6 == 0
    print("[1] ok  不同 token 派生不同 salt/flag/密文")
    print("         team-1: salt=%s flag=%s" % (salt_a, flag_a))
    print("         team-2: salt=%s flag=%s" % (salt_b, flag_b))

    # --- 2. 交叉隔离 ---
    da = load_dropper(fa["dropper.py"], "a")
    da.SALT = salt_a
    old = os.getcwd()
    os.chdir(da._tmpdir)
    try:
        assert da.unpack()["campaign"] == "nightjar"
    finally:
        os.chdir(old)
    print("[2a] ok 本队 salt 解开本队密文")

    db = load_dropper(fa["dropper.py"], "cross")
    db.SALT = salt_b
    old = os.getcwd()
    os.chdir(db._tmpdir)
    try:
        try:
            db.unpack()
        except Exception as exc:
            print("[2b] ok 交叉解密失败:", type(exc).__name__, str(exc)[:60])
        else:
            raise AssertionError("交叉解密居然成功了")
    finally:
        os.chdir(old)
    assert log_salt(fa["assistant.log"]) == salt_a, "log 里拼出来的 salt 不对"
    print("[2c] ok assistant.log 能拼回完整 salt")

    # --- 3. CTFd 插件公式一致 ---
    for tok in ("team-1", "team-9", "user-3"):
        assert plugin_flag(tok, m) == gen.team_flag(tok, m), "插件公式与 gen 不一致: " + tok
    print("[3] ok CTFd 插件公式 == gateway 生成公式")

    # --- 4. 启动即随机：换 run secret，同一队伍的 flag/salt 必须全变 ---
    s1, s2 = secrets.token_hex(32), secrets.token_hex(32)
    assert gen.team_flag("team-1", s1) != gen.team_flag("team-1", s2)
    assert gen.team_salt("team-1", s1) != gen.team_salt("team-1", s2)
    assert plugin_flag("team-1", s1) == gen.team_flag("team-1", s1)
    print("[4] ok 换 run secret -> 同队 flag/salt 全变（启动即随机）")

    # --- 5. 可选：联调运行中的 gateway ---
    if args.url:
        qs = urllib.parse.urlencode({"token": args.token})
        blob = urllib.request.urlopen("%s/issue?%s" % (args.url.rstrip("/"), qs),
                                      timeout=15).read()
        td = tempfile.mkdtemp(prefix="verify-http-")
        try:
            zipfile.ZipFile(io.BytesIO(blob)).extractall(td)
            pack = os.path.join(td, "ai-maldrop")
            data = {n: open(os.path.join(pack, n), "rb").read()
                    for n in ("assistant.log", "dropper.py")}
            salt = log_salt(data["assistant.log"])
            d = load_dropper(data["dropper.py"], "http")
            d.SALT = salt
            old = os.getcwd()
            os.chdir(pack)
            try:
                payload = d.unpack()
                d.deliver(payload)
            finally:
                os.chdir(old)
            frag = {}
            for name in os.listdir(os.path.join(pack, "outbox")):
                txt = open(os.path.join(pack, "outbox", name), "rb").read().decode("utf-8", "replace")
                for mm in re.finditer(r"part(\d)\s*:\s*([A-Za-z0-9+/=]+)", txt):
                    frag[mm.group(1)] = mm.group(2)
            got = base64.b64decode(frag["1"] + frag["2"]).decode()
            assert got == gen.team_flag(args.token, m), "gateway 包解出的 flag 不对"
            body = json.dumps({"token": args.token, "flag": got}).encode()
            req = urllib.request.Request("%s/check" % args.url.rstrip("/"), data=body,
                                         headers={"Content-Type": "application/json"})
            res = json.loads(urllib.request.urlopen(req, timeout=15).read().decode())
            assert res.get("correct") is True, "gateway /check 判定失败"
            print("[5] ok gateway 全链路:", got)
        finally:
            shutil.rmtree(td, ignore_errors=True)

    print("[=] 全部通过，动态 flag 题目可用")
    return 0


if __name__ == "__main__":
    sys.exit(main())