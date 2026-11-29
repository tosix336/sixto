# aimaldrop_dynflag — CTFd 动态 flag 插件

## 它解决什么

CTFd 原生 flag 是**全局静态**的：一道题所有队伍共用一个值，一个人做出来就能发给全队、发给朋友。
本插件把校验改成 **按提交者身份即时派生**，再配合 `../gateway.py` 的 **启动即随机 run secret**，
实现真正的「每队不同 + 每次重启全换」：

```
token      = "team-<队伍ID>"       （个人赛 "user-<用户ID>"）
run_secret = gateway.py 每次启动时 secrets.token_hex(32) 现场生成
salt       = "s3cr3t-" + HMAC-SHA256(run_secret, "salt:" + token)[:8]
flag       = "flag{"   + HMAC-SHA256(run_secret, "flag:" + token)[:24] + "}"
```

与 `../gen.py` 的 `team_flag()/team_salt()` 逐字节一致，`../verify.py` 会交叉校验。

## 安装

1. 把 `aimaldrop_dynflag/` 整个目录拷进 CTFd 的插件目录：

   ```
   CTFd/plugins/aimaldrop_dynflag/__init__.py
   ```

2. 让 CTFd 进程能读到 gateway 写出的 `master.key`：设置环境变量

   ```bash
   export AIMD_MASTER_FILE=/var/lib/aimd/master.key
   ```

   Docker 部署就把同一个卷挂给两个容器：

   ```yaml
   services:
     ctfd:
       environment:
         - AIMD_MASTER_FILE=/var/lib/aimd/master.key
       volumes:
         - aimd_master:/var/lib/aimd
     gateway:
       environment:
         - AIMD_MASTER_FILE=/var/lib/aimd/master.key
       volumes:
         - aimd_master:/var/lib/aimd
   volumes:
     aimd_master:
   ```

   想完全固定（调试 / 复现）就两边同时设 `AIMD_MASTER`，优先级高于文件。

3. 重启 CTFd，日志里应出现：

   ```
   [aimaldrop] 动态 flag 已接管（marker=AIMD_DYNAMIC）
   ```

4. 建题：类型选 **standard**，flag 填占位串：

   ```
   AIMD_DYNAMIC
   ```

## 启动即随机的语义

- gateway 每次启动都会生成新的 32 字节 run secret，覆盖 `master.key`；
- 插件**每次校验时都重新读文件**，所以 gateway 一重启，所有队伍的 flag 立刻换新，CTFd 不用重启；
- 已经记分的 solve 不受影响，没交的队伍需要重新取包解题；
- 题目描述里最好写一句：「服务重启后 flag 会变，请重新取包。」

## 选手怎么拿自己的附件

```
下载: http://<gateway>:8000/issue?token=team-<你的队伍ID>
队伍 ID: /api/v1/teams/me 或队伍资料页 URL
```

取包 → 解包 → 解出 `flag{...}` → 回 CTFd 提交。校验按**你自己的** token 派生，抄别人的 flag 不得分。

## 安全模型

- `run secret` 只在服务端：gateway 内存 + `master.key` 文件（0600），选手拿不到；
- token 可以公开，它只是"取哪份附件"的索引，单独泄露不产生 flag；
- 想拿 flag 只有一条路：解你自己那份投递器（也就是做题）；
- `master.key` 绝不能进镜像、仓库或题目描述；`.gitignore` 已屏蔽。

## 兼容性备注

- 只对继承 `CTFd.plugins.challenges.BaseChallenge.attempt` 的题型生效（standard 满足）；
- 接口签名按 CTFd 3.x：`attempt(cls, challenge, request) -> (bool, str)`，
  提交值取 `request.form or request.get_json()["submission"]`；
- 若某个插件自定义了 challenge type 并覆盖 `attempt`，本题请在 standard 类型下建。

## 不用 CTFd 的平台

任何平台只要能发 HTTP 就行：

```bash
curl -X POST http://<gateway>:8000/check \
     -H 'Content-Type: application/json' \
     -d '{"token":"team-7","flag":"flag{...}"}'
# => {"correct": true, "flag": "flag{...}"}
```