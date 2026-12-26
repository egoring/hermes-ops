#!/usr/bin/env python3
"""triage에 멈춘 카드를 제목·본문 그대로 되살린다 (LLM 호출 없음).

자동 분해를 끈 뒤(12-26) 두 번 막힌 카드는 triage에 멈춘다. `hermes kanban unblock`은 triage 카드에 듣지 않는다.
사용: python3 ~/.hermes/scripts/kanban_untriage.py <보드> <카드 id>
되살리면 담당 봇이 바로 다시 시작하니, 결정 내용은 먼저 카드에 코멘트로 남긴다.
"""
import os
import sys
from pathlib import Path

ROOT = Path.home() / ".hermes/hermes-agent"
PY = ROOT / "venv/bin/python"


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    if os.environ.get("_UNTRIAGE") != "1":  # Hermes 파이썬으로 다시 실행한다
        if not PY.exists():
            sys.exit(f"Hermes 파이썬이 없다: {PY}")
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}
        env["_UNTRIAGE"] = "1"
        os.execve(str(PY), [str(PY), str(Path(__file__).resolve()), *sys.argv[1:]], env)
    board, tid = sys.argv[1:]
    # 없는 보드 이름이면 빈 DB가 새로 생기므로 먼저 확인한다
    db = Path.home() / ".hermes/kanban/boards" / board / "kanban.db"
    if not db.is_file() or db.stat().st_size == 0:
        sys.exit(f"보드가 없다: {board}")
    sys.path.insert(0, str(ROOT))
    from hermes_cli import kanban_db, kanban_db_connect
    conn = kanban_db_connect.connect(board=board)
    row = conn.execute("select status, title from tasks where id = ?", (tid,)).fetchone()
    if row is None:
        sys.exit(f"카드가 없다: {tid}")
    if row[0] != "triage":
        sys.exit(f"triage 상태가 아니다: {tid} 는 {row[0]}. 바꾸지 않았다")
    ok = kanban_db.specify_triage_task(conn, tid, author="untriage")
    conn.commit()
    now = conn.execute("select status from tasks where id = ?", (tid,)).fetchone()[0]
    print(f"{'되살림' if ok else '실패'}: {tid} triage → {now} | {row[1][:60]}")
    sys.exit(0 if ok else 1)


main()
