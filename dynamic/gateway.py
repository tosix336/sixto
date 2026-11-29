# -*- coding: utf-8 -*-
"""AI-投递-01 动态 flag 网关

端点:
    GET  /                  说明页（下载 + 校验表单）
    GET  /issue?token=XXX   下载该凭证专属的附件包 (zip)
    POST /check             校验 flag: {"token": "...", "flag": "..."}
    GET  /healthz           存活探针

环境变量:
    AIMD_MASTER   主密钥，上线必须改（默认 dev-only-change-me）
    AIMD_HOST     监听地址，默认 0.0.0.0
    AIMD_PORT     监听端口，默认 8000
    AIMD_BASE_URL 对外访问地址（写进说明页用），可选

启动:
    set AIMD_MASTER=换成你自己的长随机串
    python gateway.py
"""
import hmac
import json
import os
import re
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen  # noqa: E402

MASTER = os.environ.get("AIMD_MASTER", gen.DEFAULT_MASTER)
HOST = os.environ.get("AIMD_HOST", "0.0.0.0")
PORT = int(os.environ.get("AIMD_PORT", "8000"))
BASE_URL = os.environ.get("AIMD_BASE_URL", "")

TOKEN_RE = re.compile(r"^[A-Za-z0-9_.@-]{4,64}$")

INDEX = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>AI-投递-01 · 动态实例</title>
<style>
body{font-family:"Microsoft YaHei",sans-serif;max-width:760px;margin:40px auto;color:#222;line-height:1.7}
code{background:#f2f2f2;padding:1px 5px;border-radius:3px}
input{width:320px;padding:6px 8px}
button{padding:6px 16px;cursor:pointer}
.box{border:1px solid #ddd;padding:14px 18px;border-radius:6px;margin:18px 0}
</style></head><body>
<h1>AI-投递-01 · 诚实的小助手</h1>
<p>本题 flag 按你的<strong>访问凭证</strong>单独派生，每队都不一样。</p>

<div class="box">
<h3>1. 领取你的投递器</h3>
<form action="/issue" method="get">
  凭证 token: <input name="token" placeholder="平台下发的 token" value="">
  <button type="submit">下载附件包</button>
</form>
<p style="color:#888;font-size:13px">同一个 token 永远下载到同一份包；换 token，投递器密文和 flag 都会变。</p>
</div>

<div class="box">
<h3>2. 校验 flag</h3>
<form id="chk">
  <p>token: <input name="token" placeholder="同上"></p>
  <p>flag: <input name="flag" placeholder="flag{...}"></p>
  <button type="submit">校验</button>
</form>
<pre id="out" style="color:#0a7"></pre>
</div>

<div class="box">
<h3>3. 命令行玩法</h3>
<pre>curl -o pack.zip "http://HOST:PORT/issue?token=你的token"
unzip pack.zip &amp;&amp; cd ai-maldrop
grep -n salt assistant.log
# 补全 dropper.py 的 SALT 后: python dropper.py</pre>
</div>
<script>
document.getElementById('chk').addEventListener('submit', async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const body = JSON.stringify({token: fd.get('token'), flag: fd.get('flag')});
  const r = await fetch('/check', {method:'POST', body, headers:{'Content-Type':'application/json'}});
  const j = await r.json();
  document.getElementById('out').textContent = JSON.stringify(j, null, 2);
});
</script>
</body></html>
"""


class Handler(BaseHTTPRequestHandler):
    server_version = "AIMD/1.0"
    protocol_version = "HTTP/1.1"

    # ---------- helpers ----------
    def _send(self, code, body, ctype="application/json; charset=utf-8", headers=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code, obj):
        return self._send(code, json.dumps(obj, ensure_ascii=False))

    def log_message(self, fmt, *args):
        sys.stderr.write("[gateway] %s %s\n" % (self.address_string(), fmt % args))

    @staticmethod
    def _token(value):
        value = (value or "").strip()
        if not TOKEN_RE.match(value):
            return None
        return value

    # ---------- routes ----------
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        if path == "/":
            return self._send(200, INDEX.replace("HOST:PORT", BASE_URL or "%s:%d" % (HOST, PORT)),
                              "text/html; charset=utf-8")
        if path == "/healthz":
            return self._send(200, "ok", "text/plain; charset=utf-8")
        if path == "/issue":
            qs = urllib.parse.parse_qs(parsed.query)
            token = self._token((qs.get("token") or [""])[0])
            if not token:
                return self._json(400, {"error": "token 非法（4-64 位字母数字及 _ . @ -）"})
            files, _flag, _salt = gen.build_pack(token, MASTER)
            data = gen.pack_zip(files, token)
            name = "ai-maldrop-%s.zip" % token[:8]
            return self._send(200, data, "application/zip", {
                "Content-Disposition": 'attachment; filename="%s"' % name,
            })
        return self._json(404, {"error": "not found"})

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path.rstrip("/") != "/check":
            return self._json(404, {"error": "not found"})

        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        raw = self.rfile.read(length) if length > 0 else b""

        ctype = (self.headers.get("Content-Type") or "").lower()
        try:
            if "application/json" in ctype:
                payload = json.loads(raw.decode("utf-8") or "{}")
            else:
                payload = {k: v[0] for k, v in urllib.parse.parse_qs(raw.decode("utf-8")).items()}
        except (ValueError, UnicodeDecodeError):
            return self._json(400, {"error": "请求体解析失败"})

        if not isinstance(payload, dict):
            return self._json(400, {"error": "请求体必须是对象"})

        token = self._token(str(payload.get("token", "")))
        given = str(payload.get("flag", "")).strip()
        if not token:
            return self._json(400, {"error": "token 非法"})
        if not given:
            return self._json(400, {"error": "flag 为空"})

        expect = gen.team_flag(token, MASTER)
        if hmac.compare_digest(given, expect):
            return self._json(200, {"correct": True, "flag": given})
        return self._json(200, {"correct": False, "message": "不对，再看看你那份包"})

    def do_HEAD(self):
        return self._json(405, {"error": "method not allowed"})


def main():
    if MASTER == gen.DEFAULT_MASTER:
        sys.stderr.write("[warn] AIMD_MASTER 还是默认值，上线前务必改成你自己的长随机串\n")
    httpd = ThreadingHTTPServer((HOST, PORT), Handler)
    httpd.daemon_threads = True
    print("[gateway] listening on http://%s:%d  (master=%s****)"
          % (HOST, PORT, MASTER[:4]))
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[gateway] bye")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()