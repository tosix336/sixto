# -*- coding: utf-8 -*-
"""CTFd 插件：AI-投递-01 动态 flag（per-team + 启动即随机）

安装：
    1. 整个 aimaldrop_dynflag/ 目录放进 CTFd 的 CTFd/plugins/
    2. CTFd 进程设置 AIMD_MASTER_FILE，指向 gateway.py 写出的 master.key
       （两个容器共享同一个卷；或者直接设 AIMD_MASTER 与环境变量固定值）
    3. 重启 CTFd

用法：
    CTFd 建题，类型 standard，flag 填占位串：AIMD_DYNAMIC
    选手提交时本插件接管校验：
        token = "team-<队伍ID>"（个人赛 "user-<用户ID>"）
        flag  = "flag{" + hmac_sha256(run_secret, "flag:"+token)[:24] + "}"

关键点：
    - run_secret 由 gateway.py **每次启动随机生成**，插件每次校验时实时读文件；
      所以 gateway 重启后所有 flag 自动换新，不需要重启 CTFd；
    - 抄别人的 flag 交上来不得分（按你自己的 token 派生比对）；
    - token 可以公开，它只是"取哪份附件"的索引，泄露不了 flag。
"""
import hashlib
import hmac
import os

from CTFd.models import Flags
from CTFd.plugins.challenges import BaseChallenge
from CTFd.utils.user import get_current_team, get_current_user

MARKER = "AIMD_DYNAMIC"
ENV_MASTER = (os.environ.get("AIMD_MASTER") or "").strip()
MASTER_FILE = (os.environ.get("AIMD_MASTER_FILE") or "").strip()

_ORIG_ATTEMPT = None


def current_master():
    """每次调用都读一遍文件，保证 gateway 重启后立刻换 key"""
    if ENV_MASTER:
        return ENV_MASTER
    if not MASTER_FILE:
        return None
    try:
        with open(MASTER_FILE, "r", encoding="utf-8") as f:
            return f.read().strip() or None
    except OSError:
        return None


def token_for(team, user):
    if team:
        return "team-%d" % team.id
    return "user-%d" % user.id


def dyn_flag(token, master):
    h = hmac.new(master.encode("utf-8"), ("flag:" + token).encode("utf-8"),
                 hashlib.sha256).hexdigest()
    return "flag{%s}" % h[:24]


def _patched_attempt(cls, challenge, request):
    marker = Flags.query.filter_by(challenge_id=challenge.id, content=MARKER).first()
    if marker is None:
        return _ORIG_ATTEMPT(cls, challenge, request)

    data = request.form or request.get_json() or {}
    submission = (data.get("submission") or "").strip()

    team = get_current_team()
    user = get_current_user()
    if team is None and user is None:
        return False, "Incorrect"

    master = current_master()
    if not master:
        return False, "Incorrect"

    token = token_for(team, user)
    expect = dyn_flag(token, master)
    if hmac.compare_digest(submission, expect):
        return True, "Correct"
    return False, "Incorrect"


def load(app):
    global _ORIG_ATTEMPT
    if not ENV_MASTER and not MASTER_FILE:
        app.logger.warning(
            "[aimaldrop] 既没设 AIMD_MASTER 也没设 AIMD_MASTER_FILE，题目会解不开"
        )
    elif not current_master():
        app.logger.warning(
            "[aimaldrop] 暂时读不到 run secret（%s），gateway 启动后会自动生效",
            MASTER_FILE or "AIMD_MASTER",
        )
    if _ORIG_ATTEMPT is None:
        _ORIG_ATTEMPT = BaseChallenge.attempt.__func__
        BaseChallenge.attempt = classmethod(_patched_attempt)
        app.logger.info("[aimaldrop] 动态 flag 已接管（marker=%s）", MARKER)