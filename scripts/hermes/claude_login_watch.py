#!/usr/bin/env python3
"""Claude 구독 로그인(봇 4개 공용 OAuth) 만료 예고 알림 — no-agent cron, LLM 토큰 0.

12-10에 로그인(refresh token)이 만료돼 봇 4개가 한꺼번에 멈췄다. 그 재발 방지.
- `claude auth status`의 loginExpiresAt을 읽는다(accessToken의 expiresAt은 몇 시간마다 자동 갱신되므로 보지 않는다).
- 남은 기간이 WARN_DAYS 이하이거나 로그아웃 상태면 #알림에 멘션. 하루 한 번 실행이므로 최대 하루 1건.
- 토큰 값은 읽지도 출력하지도 않는다.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _notify  # noqa: E402

CLAUDE = os.path.expanduser("~/.local/bin/claude")
WARN_DAYS = 3


def main() -> int:
    try:
        out = subprocess.run([CLAUDE, "auth", "status"], capture_output=True, text=True, timeout=60).stdout
        st = json.loads(out)
    except Exception as e:  # 상태를 못 읽는 것 자체가 알릴 일
        _notify.send(f"⚠️ Claude 로그인 상태 확인 실패: {type(e).__name__}. 데스크톱에서 `claude auth status` 확인 필요", mention=True)
        return 1
    if not st.get("loggedIn"):
        _notify.send("⛔ Claude 구독 로그인이 풀렸어요 — 봇 4개가 응답 못 해요. 터미널에서 `claude` → `/login`", mention=True)
        return 0
    exp = st.get("loginExpiresAt")
    if not exp:
        return 0
    left = dt.datetime.fromisoformat(exp.replace("Z", "+00:00")) - dt.datetime.now(dt.timezone.utc)
    days = left.total_seconds() / 86400
    if days <= WARN_DAYS:
        local = dt.datetime.fromisoformat(exp.replace("Z", "+00:00")).astimezone().strftime("%m-%d %H:%M")
        _notify.send(f"⏰ Claude 구독 로그인 만료 {days:.1f}일 전({local}). 만료되면 봇 4개가 멈춰요. "
                     "running 카드가 없을 때 터미널에서 `claude` → `/login` 해 주세요.", mention=True)
    print(f"loginExpiresAt {exp} (남은 {days:.1f}일)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
