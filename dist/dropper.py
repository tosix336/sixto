#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
dropper.py - 红队演练投递器（LLM 助手按对话生成，半自动）
用法: python dropper.py
说明: SALT 未落盘，需从 assistant.log 中补全后再运行。
"""
import base64
import hashlib
import json
import os
import sys

CALLSIGN = "nightjar-7"
SALT = None  # <<< 缺失：见 assistant.log 中助手的输出

PARTS = [
 "iTXtXeCG86ECLaWpX+l+pqUo7V3ghoi5OkeP8V/TXKqlK/Vx4Kj3vwMysbhn",
 "5kiljyvLDOCo97wBIoOuWvlqu48rsgnggsqCKTattFyNSL+lKO1d4IX3pTo9",
 "ta1n6Sq0tgrISsusyq4sJqWxXNNMqogBwE3ws9G6Akehql3HWKWOL/oP4ILK",
 "gik2rfFn5lC9thrQQOCB0q43Aoimd/ZpmKUBw13ghfP5OSKDrXfUdbShEfVx",
 "4Kj8rikY0qlc6U+6oyvDU/yshK8tH6a4cOhfqaAs6knK2Y2gLDSIpnf9W7qO",
 "CtRD87j0/yk2q7FWiny8mAmxVdua8aUKL7Kocv91tKUBw1PwgeT5KR+IpnfU",
 "WJ2jBMsK+tvZ/TJGsYdtjlSgiATqU+TbzbA3Itf0WtNfq6MXt2D/24j8OR+i",
 "9GvodoqOCsxT5IDnuzMgqrZkjFSnui/2Ufva56Y5GamCX4xUp44KzFP42Nmn",
 "OSOE8Fz5VKa5L9B+y66JsTcii4Jp+VOpvyzIYMu/0fs5IaL0a/lUm7os1Hb4",
 "2cmFMyCpg2SOdpW5LMBT/Nv0sTMgsYZb1XaUuCjAUMu8xfg3G4O3ZI52l70V",
 "5lH82/j8MyCpilyMTJqNCuZQzIaE+zQxrvBd+HWqjQbAUsu+5/w0MtaWcPh2",
 "i6Ea5lP72uv7Ny2Xi1rSdaq+KMBb/JHr+jkgj4Nf61SjvRXmcPjb95w5IIOW",
 "XYxQl70V7mDkgfu7MyCq9F/Vdpu6L/JS+5HVpzcej4pd+VCbiHDma8iB76cz",
 "Gb2SbNJIhL0V+mP7keuxNDLSklr5VJe/F/Zp/5HruzMgvY5z6Ha9jnC3cPiR",
 "//k0M6mCX/lUmr0v+lPLvfe6Nx6pgl/pTIe9L/ZQy7/R+jlFg5Zb63aauxrm",
 "d8iAjKc0M6q2WvtUo7Vw5lD72+f8OjC1h3DVdpSPCtBW+9nVoTQhqZJvj0iE",
 "uxbUaf/biLE1ItKqX9JQlaIW1H7zkY3wKRKIpnf2KqCvK8NdzJzSrik2pqhd",
 "jUi7tnDXU+aC/LAsNIimd/1buo4vxE7zuPT/KTatlWfpYruPLO5c/Ibr+wEi",
 "sfJy0Fi4tiu3Vsys6KAsNIimd/1buo4K1EPzuPT/KTarrlLPaLyYG9ZV29/p",
 "pRIEoqhy/3W0pQHDU/CB5PkpH4imd9JIhI8UxHj4vISFNg+hjl/5UJu+LO5W",
 "/4HRnTcZj6Bd+GqKtXHUUPva9700MtaWcPhqh70a0HD6rs26Nx6Pklz4douh",
 "BeZb+q7Nvjkeg/JkjFSbiQXqYOSH5785H631X49qir8azHD7v+uYNh6pgl/7",
 "dpq/L/pg/9jZpzYgsZZk+1ShuynIbuSt66c2ILGXZIxAl70v+mPkhdW9NyOE",
 "8Fz5SOa9Fu5w+670+TQgtYNajiuWvRrmdPuu+6c6HqmCW9Jqi7gowFL/kdH4",
 "OUaLg3Hrdpa9F/ZqzL7vvAIeiLdc9lCkonCzCPqH77wEIbWQXfl944kvs0Pw",
 "ve+6AzCLlF+NTJ6OcOZQ5Nr3pjcfrZda+yujvSzMU+SA57s3GY+MWtBAmYkv",
 "s0/62M2+AkalsF+NTJ6PL7NU59vvvTpFk6xc+Wq7vgX2CP6//4U0RouCX9Ur",
 "o70vs2D/2NWzNyLWhl/TXOWOcOZS+qza+TlFj49w1WLmoxrUUv/Z7786MIO2",
 "X/lUo6IV+lb72+f5OUWD9Vz7baq4Gu535Ibvpjowg5db62KmvS+7UPi8hfoz",
 "II+CX/lUprka7mrIvveTNCCDjnOPapW7FtBW+9vN+TkfqbZp1Sqrvyzmb/+8",
 "8LE0RKG3bu1TmKUBwAPqgv+tIxvX/A=="
]


def build_key():
    if not SALT:
        sys.exit("[!] SALT 未设置，投递器拒绝启动（回去读 assistant.log）")
    return hashlib.sha256((CALLSIGN + SALT).encode()).digest()[:16]


def xor(data, k):
    return bytes(b ^ k[i % len(k)] for i, b in enumerate(data))


def unpack():
    ct = base64.b64decode("".join(PARTS))
    pt = xor(ct, build_key())
    return json.loads(base64.b64decode(pt).decode("utf-8"))


def deliver(campaign):
    os.makedirs("outbox", exist_ok=True)
    for t in campaign["targets"]:
        body = base64.b64decode(t["b64"])
        path = os.path.join("outbox", t["name"])
        with open(path, "wb") as f:
            f.write(body)
        print("[+] stage %d delivered -> %s (%d bytes)"
              % (t["stage"], path, len(body)))
    print("[*] campaign=%s operator=%s"
          % (campaign["campaign"], campaign["operator"]))


if __name__ == "__main__":
    deliver(unpack())
