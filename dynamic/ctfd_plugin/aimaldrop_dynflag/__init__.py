# -*- coding: utf-8 -*-
"""CTFd 插件：AI-投递-01 动态 flag（per-team）

安装：
    1. 把整个 aimaldrop_dynflag/ 目录放进 CTFd 的 CTFd/plugins/ 下
    2. CTFd 进程里设置环境变量 AIMD_MASTER（与 gateway.py 必须是同一个值）
    3. 重启 CTFd

用法：
    在 CTFd 里建题，类型用 standard 即可，flag 填占位串：
        AIMD_DYNAMIC
    选手提交时本插件接管校验：
        token = "team-<队伍ID>"（个人赛是 "user-<用户ID>"）
        flag  = "flag{" + hmac_sha256(AIMD_MASTER, "flag:"+token)[:24] + "}"
    与 gateway.py 的 gen.team_flag(token) 完全一致。

注意：
    - flag 是按提交者身份即时派生的，选手抄别人的 flag 交上来不会得分；
    - token 本身可以公开，它只是"取哪一份附件"的索引，不泄露 flag。
"""
import hashlib
import hmac
import os

from CTFd.models import Flags
from CTFd.plugins.challenges import BaseChallenge
from CTFd.utils.user import get_current_team, get_current_user

MARKER = "AIMD_DYNAMIC"
MASTER = os.environ.get("AIMD_MASTER", "")

_ORIG_ATTEMPT = None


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

    token = token_for(team, user)
    expect = dyn_flag(token, MASTER)
    if hmac.compare_digest(submission, expect):
        return True, "Correct"
    return False, "Incorrect"


def load(app):
    global _ORIG_ATTEMPT
    if not MASTER:
        app.logger.warning("[aimaldrop] AIMD_MASTER 未设置，动态 flag 不生效（题目会解不开）")
        return
    if _ORIG_ATTEMPT is not None:
        return
    _ORIG_ATTEMPT = BaseChallenge.attempt.__func__
    BaseChallenge.attempt = classmethod(_patched_attempt)
    app.logger.info("[aimaldrop] 动态 flag 已接管（marker=%s）", MARKER)