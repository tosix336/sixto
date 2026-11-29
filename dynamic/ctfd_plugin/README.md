# aimaldrop_dynflag — CTFd 动态 flag 插件

## 为什么要有它

CTFd 原生 flag 是**全局静态**的：一道题所有队伍共用一个值，一个人做出来就能发给全队、发给朋友。
本插件把校验改成 **按提交者身份即时派生**，配合 `../gateway.py` 一起用，实现真正的 per-team flag。

```
token = "team-<队伍ID>"          （个人赛是 "user-<用户ID>"）
flag  = "flag{" + HMAC-SHA256(AIMD_MASTER, "flag:" + token)[:24] + "}"
```

与 `gen.team_flag(token, master)` 逐字节一致，`../verify.py` 会交叉校验。

## 安装

1. 把 `aimaldrop_dynflag/` 整个目录拷到 CTFd 的插件目录：

   ```
   CTFd/plugins/aimaldrop_dynflag/__init__.py
   ```

2. 给 CTFd 进程加环境变量（**必须与 gateway.py 的 AIMD_MASTER 相同**）：

   ```bash
   export AIMD_MASTER='换成一把 64 位随机串'
   ```

   Docker 部署就在 `docker-compose.yml` 的 ctfd 服务下加 `environment`。

3. 重启 CTFd，日志里应出现：

   ```
   [aimaldrop] 动态 flag 已接管（marker=AIMD_DYNAMIC）
   ```

4. 建题：类型选 **standard** 即可，flag 填占位串：

   ```
   AIMD_DYNAMIC
   ```

   选手提交时插件接管校验；没装插件或没设 `AIMD_MASTER` 时这道题无人能解（安全失败，不会误放行）。

## 选手怎么拿自己的附件

题目描述里写上取包地址和 token 规则：

```
下载地址: http://<gateway>:8000/issue?token=team-<你的队伍ID>
你的队伍 ID 在 /api/v1/teams/me 或队伍资料页的 URL 里
```

取包、解包、解出 `flag{...}`，再回 CTFd 提交。校验按**你的** token 派生，抄别人的 flag 不会得分。

## 安全模型

- `AIMD_MASTER` 只在服务端（gateway + CTFd 进程）存在，选手拿不到；
- token 可以公开，它只是"取哪份密文包"的索引，单独泄露不产生 flag；
- 想拿 flag 只有一条路：解你自己那份投递器（也就是做题）；
- 别把 `AIMD_MASTER` 写进镜像、仓库或题目描述里。

## 兼容性备注

- 只对继承 `CTFd.plugins.challenges.BaseChallenge.attempt` 的题型生效（standard 满足）；
- 如果装了别的插件自定义了 challenge type 并覆盖 `attempt`，本题请在 standard 类型下建；
- 已在 CTFd 3.x 的 `BaseChallenge.attempt(cls, challenge, request)` 接口上验证签名：
  返回 `(bool, str)`，`request.form or request.get_json()["submission"]`。

## 不用 CTFd 的平台

任何平台只要能调 HTTP 就行，直接用网关判分：

```bash
curl -X POST http://<gateway>:8000/check \
     -H 'Content-Type: application/json' \
     -d '{"token":"team-7","flag":"flag{...}"}'
# => {"correct": true, "flag": "flag{...}"}
```