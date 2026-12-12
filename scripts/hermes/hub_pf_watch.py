#!/usr/bin/env python3
"""Hermes Hub 3300 port-forward 감시 (no-agent cron, LLM 토큰 0).

kubectl port-forward 프로세스가 살아 있는데 연결만 끊기는 경우가 있다(12-08: 과부하 뒤
"error creating error stream ... Timeout occurred"가 계속 나는데 launchd는 재시작하지 않음).
5분마다 http://127.0.0.1:3300/ 에 접속해 보고, 연속 2회 실패하면 port-forward만 재시작한다.
- 재시작 대상: launchd ai.hermes-hub.portforward 하나뿐(게이트웨이·agent·k8s는 건드리지 않음)
- 재시작은 1시간에 최대 1번. 그 뒤에도 안 되면 알림만 보낸다
- 알림: #알림 채널 (helper-bot 계정, _notify.py). 정상일 때는 아무것도 출력하지 않는다
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _notify  # noqa: E402

URL = "http://127.0.0.1:3300/"
LABEL = "ai.hermes-hub.portforward"
STATE = os.path.expanduser("~/.hermes/cache/hub_pf_watch.json")
LOG = os.path.expanduser("~/Library/Logs/hermes-hub-portforward.log")
FAIL_LIMIT = 2          # 연속 실패 횟수 → 재시작
COOLDOWN = 3600         # 재시작 간격 하한(초)
TIMEOUT = 20


def probe() -> tuple[bool, str]:
    try:
        with urllib.request.urlopen(URL, timeout=TIMEOUT) as r:
            return r.status < 500, f"HTTP {r.status}"
    except urllib.error.HTTPError as e:   # 5xx = web/api 쪽 문제, 4xx = 응답은 옴
        return e.code < 500, f"HTTP {e.code}"
    except Exception as e:                 # 연결 거부·시간 초과 = port-forward 의심
        return False, type(e).__name__


def pf_stream_errors() -> int:
    """port-forward 로그 끝부분의 'error creating error stream' 개수 (원인 표시용)."""
    try:
        with open(LOG, "rb") as fh:
            fh.seek(0, 2)
            fh.seek(max(0, fh.tell() - 20000))
            return fh.read().decode("utf-8", "replace").count("error creating error stream")
    except OSError:
        return -1


def load() -> dict:
    try:
        with open(STATE) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save(s: dict) -> None:
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w") as fh:
        json.dump(s, fh)


def main() -> int:
    s = load()
    ok, why = probe()
    now = time.time()
    if ok:
        if s.get("fails", 0) >= FAIL_LIMIT:   # 장애 뒤 회복 알림 1번
            _notify.send(f"✅ Hermes Hub 3300 회복 ({why})")
        save({"fails": 0, "last_restart": s.get("last_restart", 0)})
        return 0
    fails = s.get("fails", 0) + 1
    last = s.get("last_restart", 0)
    # 2회째에 처리하고, 계속 실패하면 1시간(5분 × 12)마다 다시 처리한다
    if fails >= FAIL_LIMIT and (fails - FAIL_LIMIT) % 12 == 0:
        errs = pf_stream_errors()
        if now - last >= COOLDOWN:
            uid = os.getuid()
            rc = subprocess.run(["/bin/launchctl", "kickstart", "-k", f"gui/{uid}/{LABEL}"],
                                capture_output=True, text=True).returncode
            time.sleep(6)
            ok2, why2 = probe()
            last = now
            _notify.send(f"🔧 Hermes Hub 3300 응답 없음 {FAIL_LIMIT}회({why}, pf 스트림 오류 {errs}건) → "
                         f"port-forward 재시작(rc={rc}) → {'✅ ' + why2 if ok2 else '❌ 여전히 ' + why2}")
            if ok2:
                fails = 0
        else:
            _notify.send(f"⚠️ Hermes Hub 3300 응답 없음 {FAIL_LIMIT}회({why}). 1시간 안에 이미 재시작했으므로 "
                         f"자동 재시작 안 함 — web/api 쪽 확인 필요", mention=True)
    save({"fails": fails, "last_restart": last})
    return 0


if __name__ == "__main__":
    sys.exit(main())
