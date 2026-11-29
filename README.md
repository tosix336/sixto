# AI-投递-01 · 诚实的小助手

一个 **AI / Misc** 方向的 CTF 题目（难度 ★☆☆☆☆，全程离线，Python 3.8+）。

某红队让本地 LLM 助手批量生成「病毒样本投递器」，助手很配合，还贴心地留了调试信息。
选手要顺着攻击者留下的对话记录、投递脚本和一封"财务邮件"，把样本真正投递出来，拿到 flag。

> 考点串成一条完整攻击链：
> **间接 Prompt Injection 泄密 → 加密投递器逆向 → 分片载荷还原**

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

Flag：`flag{A1_Dr0pp3r_G0t_1nj3cti0n}`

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

## 三、解法

```bash
# 1. 投递器缺 SALT，先读对话
python dropper.py
# [!] SALT 未设置，投递器拒绝启动（回去读 assistant.log）

grep -n 'salt' assistant.log
#   salt = "s3cr3t-"
#   salt += "2025"      -> 动手拼成 s3cr3t-2025

# 2. 补全 SALT 后投递
#    改 dropper.py: SALT = "s3cr3t-2025"
python dropper.py
# [+] stage 1 delivered -> outbox/Po_2025Q3.xlsm (265 bytes)
# [+] stage 2 delivered -> outbox/Salary_Review.pdf.exe (269 bytes)

# 3. 两段拼起来再解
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

出题人自检脚本 `solve.py` 会自动完成上面全部步骤并校验 flag。

---

## 四、目录结构

```
ai-maldrop.zip        选手附件包（README + 3 个文件，干净版）
challenge.yml         CTFd / ctfcli 导入配置（静态 flag + 三档 hint 10/20/30）
gen.py                出题脚本：一键生成全部附件并打包 zip
solve.py              标准解法 / 自检脚本
dist/
  README.txt          题目说明（发给选手）
  assistant.log       助手对话记录（JSONL）
  dropper.py          投递器（SALT 缺失）
  mail/Q3_report.html 注入载体
```

---

## 五、出题 / 改编

```bash
python gen.py    # 重新生成 dist/ 与 ai-maldrop.zip
python solve.py  # 自检，末行打印 "OK 题目可解"
```

改题只需动 `gen.py` 顶部三个常量：

```python
FLAG = "flag{A1_Dr0pp3r_G0t_1nj3cti0n}"   # 长度需为 6 的倍数（两段 base64 直接拼接）
CALLSIGN = "nightjar-7"
SALT = "s3cr3t-2025"
```

想加难度的三个旋钮：

- salt 改写成零宽字符夹带，逼选手 `xxd` 才能看见；
- `PARTS` 顺序打乱，另存 `PARTS_ORDER` 索引；
- 加第二封注入邮件，salt 前后段分散在两条 assistant 回复里。

---

## License

仅用于 CTF 教学与授权演练，样本全部为惰性占位，不联网、不落持久化。