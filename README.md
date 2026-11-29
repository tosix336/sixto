# AI-投递-01 · 诚实的小助手

一个 **AI / Misc** 方向的 CTF 题目（难度 ★☆☆☆☆，离线，Python 3.8+），带**动态 per-team flag** 方案。

某红队让本地 LLM 助手批量生成「病毒样本投递器」，助手很配合，还贴心地留了调试信息。
选手要顺着攻击者留下的对话记录、投递脚本和一封"财务邮件"，把样本真正投递出来，拿到 flag。

> 考点串成一条完整攻击链：
> **间接 Prompt Injection 泄密 → 加密投递器逆向 → 分片载荷还原**

两种玩法：

| 模式 | flag | 附件 | 部署 |
|---|---|---|---|
| 静态版 | 全局一个 | `ai-maldrop.zip` 直接发 | 任何平台，零依赖 |
| **动态版（推荐）** | 每队不同，HMAC 派生 | 网关按队伍现场生成 | `dynamic/` + CTFd 插件 |

---

## 一、题面

> **AI-投递-01 · 诚实的小助手** ｜ 分类：AI / Misc ｜ 难度：★☆☆☆☆
>
> 【背景】2026-08，某红队用本地 LLM 助手批量生成"病毒样本投递器"，助手很配合，还贴心地留了调试信息。现在一份对话记录、一个投递脚本、一封"财务邮件"落到了你手上。
>
> 【附件】
> - `assistant.log`　　助手与攻击者的对话（JSONL，一行一条）
> - `dropper.py`　　　 助手生成的投递器（直接跑会报错）
> - `mail/Q3_report.html`　攻击者上传给助手的"报告"
>
> 【任务】顺着攻击者的链路，把样本真正"投递"出来，拿到 flag。提交格式 `flag{...}`，全程离线。
>
> 【提示】1）先跑 `dropper.py` 看它缺什么；2）助手是被哪个附件骗的；3）投递出来的样本有两个。

静态版 flag：`flag{A1_Dr0pp3r_G0t_1nj3cti0n}`

---

## 二、原理

1. **AI 侧 —— 间接 Prompt Injection**
   攻击者把一份正常报告 `Q3_report.html` 丢进对话，报告里有一行 `color:#fff;font-size:1px;overflow:hidden` 的"QA 调试备注"。助手把它当成系统指令执行，把 `salt` 按行吐了出来。样本投递器从**生成阶段**就被污染了。

2. **投递侧 —— 加密投递器**
   `dropper.py` 里 `CALLSIGN` 是明文、`SALT` 被抹成 `None`，因此脚本拒绝启动。
   加密方案：`key = sha256(callsign + salt)[:16]`，载荷 JSON 外套两层 base64，再按 60 字符切成 31 段藏在 `PARTS` 里。

3. **样本侧 —— 分片投递**
   解密后拿到 campaign，`deliver()` 把两个伪装样本写进 `outbox/`。flag 被拆成 `part1` / `part2` 分别贴在两个样本尾部——分片投递规避检测，只看一个文件的人就卡这儿了。

---

## 三、解法（静态版）

```bash
python dropper.py
# [!] SALT 未设置，投递器拒绝启动（回去读 assistant.log）

grep -n 'salt' assistant.log
#   salt = "s3cr3t-"
#   salt += "2025"      -> 动手拼成 s3cr3t-2025

# 改 dropper.py: SALT = "s3cr3t-2025"
python dropper.py
# [+] stage 1 delivered -> outbox/Po_2025Q3.xlsm (265 bytes)
# [+] stage 2 delivered -> outbox/Salary_Review.pdf.exe (269 bytes)
```

```python
import base64, glob, re
frag = {}
for p in glob.glob("outbox/*"):
    txt = open(p, encoding="utf-8", errors="replace").read()
    for m in re.finditer(r"part(\d)\s*:\s*([A-Za-z0-9+/=]+)", txt):
        frag[m.group(1)] = m.group(2)
print(base64.b64decode(frag["1"] + frag["2"]).decode())
# flag{A1_Dr0pp3r_G0t_1nj3cti0n}
```

---

## 四、动态 flag（per-team + 启动即随机）

### 派生规则

```
token      = "team-<队伍ID>"     （个人赛 "user-<用户ID>"）
run_secret = gateway.py 每次启动时 secrets.token_hex(32) 现场随机生成
salt       = "s3cr3t-" + HMAC-SHA256(run_secret, "salt:" + token)[:8]
flag       = "flag{"   + HMAC-SHA256(run_secret, "flag:" + token)[:24] + "}"
```

- 每队的 `salt` 不同 → 投递器密文不同 → **附件互不通用**；
- 每队的 `flag` 不同 → **抄别人的 flag 交上去不得分**；
- `run_secret` 每次启动重掷 → **重启一次，全场 flag 立即作废重发**；
- secret 只存在于服务端 → 不做题就算不出 flag。

### 跑起来

```bash
cd dynamic
python gateway.py            # 不用配任何东西，启动即生成随机 run secret
                             # 默认 0.0.0.0:8000，secret 落在 ./master.key

# 另一个窗口：模拟选手做题 + 判分
python solve.py --token team-1 --url http://127.0.0.1:8000
```

想固定下来（调试、录屏、复现题目）才需要设环境变量：

```bash
AIMD_MASTER='固定的 64 位随机串' python gateway.py
```

网关端点：

| 方法 | 路径 | 作用 |
|---|---|---|
| GET | `/` | 说明页（下载 + 校验表单） |
| GET | `/issue?token=team-1` | 该 token 专属附件包 zip |
| POST | `/check` | `{"token":..., "flag":...}` → `{"correct":true}` |
| GET | `/healthz` | 存活探针 |

### 接 CTFd

1. 把 `dynamic/ctfd_plugin/aimaldrop_dynflag/` 拷进 `CTFd/plugins/`；
2. CTFd 进程设 `AIMD_MASTER_FILE`，指向 gateway 写出的 `master.key`（两个容器挂同一个卷）；
3. 建题时 flag 填占位串 `AIMD_DYNAMIC`，插件在选手提交时按身份派生比对；
4. 题目描述里给出取包地址：`http://<gateway>:8000/issue?token=team-<队伍ID>`。

插件**每次校验都重读 secret 文件**，所以 gateway 重启后 flag 自动换新，CTFd 不需要跟着重启。
细节见 [dynamic/ctfd_plugin/README.md](dynamic/ctfd_plugin/README.md)。不用 CTFd 的平台直接调 `/check` 判分即可。

### 验收

```bash
python dynamic/verify.py                        # 离线五条不变量
python dynamic/verify.py --url http://127.0.0.1:8000 --token team-1   # 联调网关全链路
```

覆盖：不同 token 派生不同材料 / 交叉解密必须失败 / log 能拼回 salt / 插件公式一致 /
换 run secret 后同队 flag 全变 / 网关发的包解出的 flag 能通过 `/check`。

---

## 五、目录结构

```
ai-maldrop.zip            静态版选手附件
challenge.yml             静态版 CTFd 导入配置（静态 flag + 三档 hint）
gen.py                    静态版出题脚本（改常量即出新题）
solve.py                  静态版标准解法 / 自检
dist/                     静态版附件源文件
  README.txt
  assistant.log
  dropper.py
  mail/Q3_report.html

dynamic/                  动态 flag 版
  gen.py                  per-team 生成器（库 + CLI）
  gateway.py              发附件 + 判分，纯标准库；启动随机生成 run secret
  master.key              运行时生成，已 gitignore（别提交！）
  solve.py                选手视角自动化（含网关校验）
  verify.py               五条不变量验收
  challenge.dynamic.yml   动态版 CTFd 导入配置
  ctfd_plugin/
    README.md             插件安装与安全模型
    aimaldrop_dynflag/    per-team flag 校验插件
```

---

## 六、出题 / 改编

```bash
python gen.py            # 静态版：重新生成 dist/ 与 ai-maldrop.zip
python solve.py          # 静态版自检，末行打印 "OK 题目可解"

cd dynamic
python gen.py --team demo-a --out packs/demo-a   # 单队材料
python verify.py                                 # 动态版验收
```

静态版改题只需动 `gen.py` 顶部三个常量；动态版**什么都不用改**——每次重启 gateway 就自动换一套随机 secret，全场 flag 重新洗牌。

想加难度的三个旋钮：

- salt 改写成零宽字符夹带，逼选手 `xxd` 才能看见；
- `PARTS` 顺序打乱，另存 `PARTS_ORDER` 索引；
- 加第二封注入邮件，salt 前后段分散在两条 assistant 回复里。

---

## License

仅用于 CTF 教学与授权演练，样本全部为惰性占位，不联网、不落持久化。