#!/usr/bin/env python3
"""운영용 자작 스킬과 봇 SOUL.md를 ~/.hermes 에서 복사하고, 저장소 전체를 개인정보 검사한다.

원본은 항상 ~/.hermes 쪽이다 (Hermes가 스킬을 계속 고치므로). 저장소 쪽은 스냅샷.
사용:
  python3 scripts/sync_skills.py          # 복사 + 검사
  python3 scripts/sync_skills.py --check  # 검사만 (복사 안 함)
  (그 밖의 인자는 무시한다. --help 도 복사를 실행하니 주의)
검사에 걸리면 exit 1 → 커밋/푸시하지 말고 원본을 고치거나 PII_ALLOW에 사유와 함께 추가.
"""
import re
import shutil
import sys
from pathlib import Path

HERMES = Path.home() / ".hermes"
REPO = Path(__file__).resolve().parent.parent
DEST = REPO / "skills"

# (저장소 안 경로, 원본 경로). 특정 프로젝트 전용 스킬은 넣지 않는다.
SKILLS = [
    ("default/hermes-multi-profile-bot-fleet", "skills/devops/hermes-multi-profile-bot-fleet"),
    ("reviewer-bot/kanban-verified-analysis", "profiles/reviewer-bot/skills/software-development/kanban-verified-analysis"),
    ("reviewer-bot/kanban-orchestration", "profiles/reviewer-bot/skills/software-development/kanban-orchestration"),
    ("reviewer-bot/kanban-work-delegation", "profiles/reviewer-bot/skills/software-development/kanban-work-delegation"),
    ("reviewer-bot/external-agent-prompt", "profiles/reviewer-bot/skills/autonomous-ai-agents/external-agent-prompt"),
    # reviewer-bot/kanban-task-orchestration: 12월 초 curator가 .archive 로 보관해 목록에서 뺐다 (스냅샷도 제거)
    # coder-bot/shared-thread-scope-discipline: 11-04 원본이 .archive 로 보관돼 목록에서 뺐다 (스냅샷도 제거)
]

# 운영 스크립트 스냅샷 (저장소 안 경로, ~/.hermes 기준 원본). 복사할 때 SOUL과 같은 ID 치환을 한다.
SCRIPTS = [
    ("hermes/kanban_wake.py", "scripts/kanban_wake.py"),        # SCHEDULED_UNTIL 카드 깨우기 (cron, 15분)
    ("hermes/kanban_untriage.py", "scripts/kanban_untriage.py"),  # triage에 멈춘 카드를 본문 그대로 되살리기 (수동)
    ("hermes/_notify.py", "scripts/_notify.py"),                # kanban_wake 의 Discord 알림 모듈
    ("hermes/skill_recommend.py", "hooks/skill_recommend.py"),  # 스킬 추천 pre_llm_call 훅
    ("hermes/skill_recommend_eval.py", "hooks/skill_recommend_eval.py"),  # 추천 회귀 + 실제 턴 재생 평가
    ("hermes/skill_trigger_eval.py", "hooks/skill_trigger_eval.py"),    # 모델 단위 스킬 자동 로드 평가 (대화형, 반복)
    ("hermes/skill_split_check.py", "scripts/skill_split_check.py"),    # 스킬 분할 무손실·크기 검사
    ("hermes/plugins/skill-label-guard/__init__.py", "plugins-src/skill-label-guard/__init__.py"),  # 🧩 허위 표시 제거 플러그인
    ("hermes/plugins/skill-label-guard/plugin.yaml", "plugins-src/skill-label-guard/plugin.yaml"),
    ("hermes/plugins/channel-skill-autoload/__init__.py", "plugins-src/channel-skill-autoload/__init__.py"),  # 채널 자동 로드 우회
    ("hermes/plugins/channel-skill-autoload/plugin.yaml", "plugins-src/channel-skill-autoload/plugin.yaml"),
    ("hermes/hub_pf_watch.py", "scripts/hub_pf_watch.py"),            # 대시보드 port-forward 감시·자동 재시작 (cron, 5분)
    ("hermes/claude_login_watch.py", "scripts/claude_login_watch.py"),  # 구독 로그인 만료 3일 전 알림 (cron, 매일)
]
SCRIPT_DEST = REPO / "scripts"

# 올리면 안 되는 패턴: Discord/긴 숫자 ID, 절대 홈 경로, 키·토큰 형태
# 개인 계정명 같은 추가 금지어는 scripts/pii_local.txt (한 줄에 하나, git 제외)에 둔다.
_LOCAL = Path(__file__).with_name("pii_local.txt")
_EXTRA = [re.escape(w.strip()) for w in (_LOCAL.read_text().splitlines() if _LOCAL.exists() else []) if w.strip()]
PII = re.compile(
    r"\b\d{17,20}\b|/Users/[A-Za-z0-9_.-]+"
    r"|sk-ant-[A-Za-z0-9_-]{8,}|ghp_[A-Za-z0-9]{20,}|xox[bp]-|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|[MN][A-Za-z0-9_-]{23,25}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,}"
    + "".join("|" + w for w in _EXTRA),
    re.I,
)
# SOUL.md: 복사할 때 개인 ID를 자리표시자로 바꾼다 (원본은 그대로)
SOULS = ["reviewer-bot", "coder-bot", "helper-bot", "fable-bot"]
SOUL_DEST = REPO / "souls"
_REDACT_LOCAL = Path(__file__).with_name("redact_local.txt")  # "원문<TAB>치환" 한 줄씩, git 제외


def _redact(text: str) -> str:
    text = re.sub(r"<@\d{17,20}>", "<@USER_ID>", text)
    text = re.sub(r"\b\d{17,20}\b", "<ID>", text)
    if _REDACT_LOCAL.exists():
        for line in _REDACT_LOCAL.read_text().splitlines():
            if "\t" in line:
                a, b = line.split("\t", 1)
                text = text.replace(a, b)
    return text


# 공개 저장소용: 진행 중인 프로젝트 내용이 드러나는 파일은 안내문으로 대체하고, 특정 문구는 일반화한다.
# 원본(~/.hermes)은 그대로 둔다. 프로젝트 종료 후 WITHHOLD에서 빼면 원문이 올라간다.
WITHHOLD = {
    "reviewer-bot/kanban-verified-analysis/references/external-agent-prompts.md":
        "진행 중인 프로젝트의 분석 사례가 많이 들어 있어 프로젝트 종료 후 공개한다.",
    "reviewer-bot/kanban-verified-analysis/references/probe-and-gate-design.md":
        "진행 중인 프로젝트의 분석 사례가 많이 들어 있어 프로젝트 종료 후 공개한다.",
    "reviewer-bot/kanban-work-delegation/references/measuring-what-matters.md":
        "진행 중인 프로젝트의 분석 사례가 많이 들어 있어 프로젝트 종료 후 공개한다.",
}
# 공개용 문구 치환 목록은 scripts/public_subs_local.txt (git 제외)에 둔다 — 원문을 저장소에 적지 않기 위해.
# 형식: 한 줄에 "원문<TAB>치환", 줄바꿈은 \n 으로 적는다.
_SUBS_LOCAL = Path(__file__).with_name("public_subs_local.txt")
PUBLIC_SUBS = [
    tuple(part.replace("\\n", "\n") for part in line.split("\t", 1))
    for line in (_SUBS_LOCAL.read_text().splitlines() if _SUBS_LOCAL.exists() else [])
    if "\t" in line
]
_STUB = "# (비공개 보류)\n\n{reason}\n원본: `~/.hermes/profiles/…/{rel}`\n"

IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store", "*.bak*", ".*")


def copy() -> None:
    # 원본을 먼저 전부 확인한다 — 지우고 나서 멈추면 스냅샷이 반쯤 사라진 채로 남는다
    missing = [HERMES / src for _, src in SKILLS if not (HERMES / src / "SKILL.md").exists()]
    missing += [HERMES / src for _, src in SCRIPTS if not (HERMES / src).is_file()]
    if missing:
        for m in missing:
            print(f"!! 원본 없음: {m}")
        print("아무것도 바꾸지 않았다. SKILLS/SCRIPTS 목록을 고친 뒤 다시 실행.")
        sys.exit(1)
    if DEST.exists():
        shutil.rmtree(DEST)  # 원본에서 지운 파일이 남지 않게 매번 새로 만든다
    for rel, src in SKILLS:
        shutil.copytree(HERMES / src, DEST / rel, ignore=IGNORE)
    for rel, reason in WITHHOLD.items():
        f = DEST / rel
        if f.exists():
            f.write_text(_STUB.format(reason=reason, rel=rel.split("/", 1)[1]))
    for f in [*DEST.rglob("*.md"), *DEST.rglob("*.py")]:  # 스킬 안 스크립트 예시 경로도 치환
        t = f.read_text()
        for a, b in PUBLIC_SUBS:
            t = t.replace(a, b)
        f.write_text(_redact(t))  # SOUL·스크립트와 같은 일반화 규칙을 스킬에도 적용
    print(f"복사: {len(SKILLS)}개 스킬 → {DEST.relative_to(REPO)}/ (보류 {len(WITHHOLD)}개)")
    SOUL_DEST.mkdir(exist_ok=True)
    for bot in SOULS:
        src = HERMES / "profiles" / bot / "SOUL.md"
        (SOUL_DEST / f"{bot}.md").write_text(_redact(src.read_text()))
    print(f"복사: SOUL {len(SOULS)}개 → souls/ (ID 치환)")
    for rel, src in SCRIPTS:
        d = SCRIPT_DEST / rel
        d.parent.mkdir(parents=True, exist_ok=True)
        d.write_text(_redact((HERMES / src).read_text()))
    print(f"복사: 운영 스크립트 {len(SCRIPTS)}개 → scripts/hermes/ (ID 치환)")


_SKIP = {Path(__file__).resolve(), _LOCAL.resolve(), _REDACT_LOCAL.resolve(), _SUBS_LOCAL.resolve()}


def _files():
    # 공개될 파일만 검사한다: git이 추적하거나 추적할 파일(.gitignore 제외분은 로컬 전용이라 건너뜀)
    import subprocess
    out = subprocess.run(["git", "-C", str(REPO), "ls-files", "-co", "--exclude-standard", "-z"],
                         capture_output=True, text=True, check=True).stdout
    for rel in sorted(p for p in out.split("\0") if p):
        f = REPO / rel
        if f.is_file() and f.resolve() not in _SKIP:
            yield f


def check() -> int:
    hits = 0
    for f in _files():
        for i, line in enumerate(f.read_text(errors="ignore").splitlines(), 1):
            for m in PII.finditer(line):
                hits += 1
                print(f"PII {f.relative_to(REPO)}:{i}: {m.group(0)}")
    n = sum(1 for _ in _files())
    print(f"검사: 파일 {n}개, 걸린 것 {hits}건")
    return 1 if hits else 0


if __name__ == "__main__":
    if "--check" not in sys.argv:
        copy()
    sys.exit(check())
