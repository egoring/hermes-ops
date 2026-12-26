#!/usr/bin/env python3
"""스킬 추천 훅 (Hermes shell hook, event = pre_llm_call).

질문마다 설치된 스킬 중 관련 있어 보이는 것을 최대 3개 골라 {"context": ...}로 돌려준다.
모델은 그중 실제로 도움이 되는데 로드하지 않은 것만 `💡 추천 스킬:` 한 줄로 보여준다.

- 색인: hermes-hub web `GET /api/skills-index` (이름·설명·한국어 요약·설치 프로필·동의어)
  → ~/.hermes/cache/skill_index.json 에 캐시. 15분 지나면 백그라운드로 갱신하고 이번 턴은 옛 캐시를 쓴다.
  캐시가 아예 없을 때만 2초 안에서 직접 받는다. 실패하면 추천 없이 조용히 끝낸다(fail open).
- 대상: 사람과 대화하는 플랫폼만(ALLOWED_PLATFORMS). kanban 워커·cron·자동 알림 턴에서는 아무것도 안 한다.
  단 하나, kanban 모드(스킬 라우팅 R3, 아래 "kanban 모드" 절)는 routing.json 이 켜져 있을 때만 coder 카드 첫 턴에서 돈다.
  그 조건이 하나라도 안 맞으면 kanban 은 예전처럼 `skip platform=kanban` 으로 끝난다. 대화형 경로는 바뀌지 않았다.
- 점수: 질문 단어별로 가장 무거운 필드 가중치를 더한다(OR). 이름 10 > 한국어 요약·용도 6 > 핵심 규칙 4 > 영문 설명 3.
  단어 2개 이상이 맞거나 이름이 맞고, 합계가 MIN_SCORE 이상인 것만 후보.
- 로그: ~/.hermes/logs/skill_recommend.log (턴마다 한 줄, 1MB 넘으면 비움)

옵션: --refresh (캐시만 갱신) / --explain "질문" [--profile 이름] (점수 확인용, 훅 출력 대신 표 출력)
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HOME = Path.home() / ".hermes"
CACHE = HOME / "cache" / "skill_index.json"
LOCK = HOME / "cache" / "skill_index.refresh.lock"
LOG = Path(os.environ["SKILL_RECOMMEND_LOG"]) if os.environ.get("SKILL_RECOMMEND_LOG") else HOME / "logs" / "skill_recommend.log"  # 환경변수는 테스트용
SHARED = HOME / "shared-skills"   # 봇 프로필이 skills.external_dirs로 함께 읽는 링크 모음
INDEX_URL = os.environ.get("SKILL_INDEX_URL", "http://127.0.0.1:3300/api/skills-index")
MAX_AGE = 15 * 60          # 캐시 신선도(초)
MIN_SCORE = 10             # 후보 최소 점수
REL_CUTOFF = 0.6           # 1등 점수의 60% 미만 후보는 버린다 (꼬리 잡음 제거)
TOP_N = 3
ALLOWED_PLATFORMS = {"discord", "desktop", "cli", "tui", "api_server", ""}  # "" = 플랫폼 정보 없는 대화형 세션
SKIP_PREFIXES = ("[IMPORTANT", "[ASYNC DELEGATION", "[INTERNAL NOTIFICATION", "[System:",
                 "[CONTEXT COMPACTION", "/", "# Kanban task",
                 "[kanban]")  # 디스코드로 들어오는 kanban 자동 알림 (11-16: 후보 턴의 40%가 이것이었다)

FIELDS = (("name", 10), ("ko", 6), ("key_points", 4), ("description", 3))
# 한국어 조사·어미 (긴 것부터 떼어낸다)
JOSA = sorted("은 는 이 가 을 를 에 의 로 으로 에서 에게 에게서 한테 와 과 도 만 까지 부터 처럼 보다 이랑 랑 하고 에도 으로도 로도 "
              "해줘 해주세요 하자 할까 할래 하는 하려면 해서 했어 한 할 하고 싶어 있나 있어 없나 줘 어서 아서 어줘 아줘".split(),
              key=len, reverse=True)
STOP = set("지금 이거 그거 저거 그냥 좀 혹시 어떻게 뭐야 뭐지 무엇 왜 언제 어디 누가 이번 저번 다시 한번 정도 같은 관련 "
           "방법 기능 하나 우리 너 나 내 제 있는 없는 되는 되나 돼 수 것 거 때 및 또 그리고 근데 아니 응 네 예 "
           "에서 에게 한테 파일 확인 상태 정리 요약 내용 결과 문제 사용 작업 해결 처리 추가 수정 변경 설명 "
           "오늘 내일 시간 메시지 데이터 정보 목록 전체 부분 이유 원인 다음 먼저 바로 "
           "진행 추천 준비 설계 의견 일단 계획 검토 대로 해보자 까지만 점검 순서 알려 받은 처음 같이 잡아 붙이려면 "
           "the a an to of and or for in on is are be it this that with how what can do please".split())
# 단독으로는 추천 근거가 약한 단어 (이 단어 하나만 맞으면 이름에 걸려도 후보로 안 친다)
GENERIC = set("모델 코드 로그 검색 서버 설정 봇 리뷰 웹 이미지 문서 노트 스킬 프롬프트 메모리 학습 평가 배포 "
              "알림 영상 에이전트 구조 개선 방향 함수 설계 대회 "
              "ai md claude sonnet opus gpt api cli "
              "model code test log search server config bot review web image skill prompt agent".split())


# 훅 자체 동의어 (hermes-hub 색인의 synonyms 에 더해진다)
LOCAL_SYN: dict[str, list[str]] = {
    # 비워 둔다: 동의어 원본은 hermes-hub apps/web/src/lib/skill-search.ts SYNONYMS (11-11 통일).
    # 배포 전에 급히 고쳐야 할 때만 여기 넣고, 다음 배포 때 hub로 옮긴다.
}


# 첫 질문에서만 구체적인 단어로 친다 (대화 중간의 "테스트해줘", "테스트할 수 있게" 같은 지시는 흔한 말)
FIRST_TURN_ONLY = set("테스트".split())


def is_generic(t: str) -> bool:
    """흔한 단어인가. 한국어는 조사·어미가 붙은 형태(테스트할수있게, 설계먼저)도 앞부분으로 잡는다."""
    if t in GENERIC:
        return True
    return bool(re.match(r"[가-힣]", t)) and any(re.match(r"[가-힣]", g) and t.startswith(g) for g in GENERIC)


# ---------- 색인 ----------
def fetch_index(timeout: float) -> dict | None:
    try:
        with urllib.request.urlopen(INDEX_URL, timeout=timeout) as r:
            data = json.load(r)
        if not isinstance(data, dict) or "skills" not in data:
            return None
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        tmp = CACHE.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False))
        os.replace(tmp, CACHE)  # 원자적 교체
        return data
    except Exception:
        return None


def load_index() -> dict | None:
    try:
        age = time.time() - CACHE.stat().st_mtime
        data = json.loads(CACHE.read_text())
    except (OSError, ValueError):
        return fetch_index(timeout=2.0)  # 캐시 없음: 이번만 직접 받는다
    if age > MAX_AGE:
        spawn_refresh()
    return data


def spawn_refresh() -> None:
    # 1분 안에 이미 갱신을 띄웠으면 또 띄우지 않는다
    try:
        if time.time() - LOCK.stat().st_mtime < 60:
            return
    except OSError:
        pass
    try:
        LOCK.parent.mkdir(parents=True, exist_ok=True)
        LOCK.touch()
        subprocess.Popen([sys.executable, __file__, "--refresh"], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass


# ---------- 질문 정리·단어 ----------
# Hermes가 디스코드 메시지에 붙이는 안내 문구. 사용자 말이 아니므로 판정에서 뺀다 (12-24: "messages"가 imessage로 잡혔다)
CONTEXT_LABELS = re.compile(r"^\[(?:Recent channel messages|New message)\][ \t]*$", re.M)
# 사진 첨부 안내문: 경로에 든 ".hermes"가 hermes-agent 류로 잡힌다
IMAGE_NOTE = re.compile(r"\[Image attached at: [^\]\n]*\]|^\[screenshot\][ \t]*$", re.M)
# 글 없이 파일·사진만 보낸 턴. 질문이 없으니 추천도 하지 않는다 (인용된 "> ..." 줄은 해당 없음)
EMPTY_MESSAGE = re.compile(r"^(?:\[[^\]\n]{2,32}\][ \t]*)?\(The user sent a message with no text content\)[ \t]*$", re.M)


def message_text(msg) -> str:
    if isinstance(msg, list):  # 멀티모달: 텍스트 조각만
        msg = " ".join(p.get("text", "") for p in msg if isinstance(p, dict))
    text = str(msg or "")
    if EMPTY_MESSAGE.search(text):
        return ""
    text = IMAGE_NOTE.sub(" ", CONTEXT_LABELS.sub(" ", text))
    text = text.split("--- Attached Context ---")[0]          # 첨부 문서 제외 (데스크톱)
    text = text.split("[Content of ")[0]                      # 업로드 문서 본문 제외 (디스코드)
    text = re.sub(r"\[The user sent a [^\]]*\]", " ", text)   # 업로드 안내문 제외
    text = re.sub(r"\[System:.*?\]", " ", text, flags=re.S)   # 시스템 덧붙임 제외
    text = re.sub(r"\[OUT-OF-BAND USER MESSAGE[^\]]*\]|\[/OUT-OF-BAND USER MESSAGE\]", " ", text)
    text = re.sub(r"<@!?\d+>", " ", text)                     # 디스코드 멘션
    text = re.sub(r"(?:^|(?<=\s))@?hermes_[A-Za-z0-9_.]+", " ", text)  # 이름으로 풀린 봇 멘션 (hermes_sonnet5 등)
    text = re.sub(r"^\s*\[[A-Za-z0-9_.\-]{2,32}\]\s*", "", text)  # 디스코드 화자 표시 [닉네임]
    return text.strip()[:500]


def strip_josa(t: str) -> str:
    for j in JOSA:
        if len(t) > len(j) + 1 and t.endswith(j):
            return t[: -len(j)]
    return t


def tokens(text: str) -> list[str]:
    out = []
    for t in re.findall(r"[a-z0-9][a-z0-9\-\.]*[a-z0-9]|[가-힣]+", text.lower()):
        if re.match(r"[가-힣]", t):
            t = strip_josa(t)
        # 파일명은 확장자도 따로 본다 (sales.csv → sales.csv, sales, csv): 확장자가 데이터 종류 신호다
        parts = [t] + (t.rsplit(".", 1) if re.fullmatch(r"[a-z0-9\-_]+\.(csv|tsv|xlsx?|json|parquet|ipynb|py|md|docx|pptx|pdf)", t) else [])
        for t in parts:
            if len(t) >= 2 and t not in STOP and t not in out:
                out.append(t)
    return out[:20]


def alternatives(t: str, syn: dict[str, list[str]]) -> list[str]:
    alts = [t, *syn.get(t, [])]
    if re.match(r"[가-힣]", t):  # "엑셀파일" → "엑셀" 동의어도
        for k, v in syn.items():
            if k != t and len(k) >= 2 and t.startswith(k):
                alts += v
    return list(dict.fromkeys(alts))


def contains(text: str, alt: str) -> bool:
    if re.fullmatch(r"[a-z0-9]{1,4}", alt):  # 짧은 영단어는 단어 경계로만 (bot ≠ robot)
        return re.search(rf"(?<![a-z0-9]){re.escape(alt)}(?![a-z0-9])", text) is not None
    return alt in text


# ---------- 설치 여부 ----------
def shared_names(profile: str) -> set[str]:
    """이 프로필이 공유 폴더를 읽게 설정돼 있으면 그 안의 스킬 이름들 (색인에는 프로필 폴더만 잡힌다)."""
    cfg = HOME / "config.yaml" if profile in ("", "default") else HOME / "profiles" / profile / "config.yaml"
    try:
        if "shared-skills" not in cfg.read_text():
            return set()
    except OSError:
        return set()
    names = set()
    for root, _dirs, files in os.walk(SHARED, followlinks=True):  # 항목이 심볼릭 링크라 따라간다
        if "SKILL.md" in files:
            names.add(Path(root).name)
    return names


# ---------- 점수 ----------
def score_all(index: dict, text: str, profile: str, strict: bool = False,
              overlay: dict | None = None, weights: dict | None = None, min_score: int | None = None) -> list[dict]:
    """strict=True (대화 중간 턴): 구체적인 단어가 스킬 이름에 직접 맞은 후보만.
    overlay·weights·min_score 는 kanban 모드(routing.json)만 넘긴다. 안 넘기면 예전과 똑같이 돈다."""
    def gen(t: str) -> bool:
        return is_generic(t) or (strict and any(t.startswith(g) for g in FIRST_TURN_ONLY))
    syn = {**(index.get("synonyms") or {})}
    for k, v in LOCAL_SYN.items():
        syn[k] = list(dict.fromkeys([*syn.get(k, []), *v]))
    for k, v in (overlay or {}).items():  # routing.json synonyms_overlay (kanban 질의 전용)
        syn[k] = list(dict.fromkeys([*syn.get(k, []), *v]))
    fields_w = FIELDS if not weights else tuple((f, int(weights.get(f, wt))) for f, wt in FIELDS)
    name_w = dict(fields_w)["name"]
    floor = MIN_SCORE if min_score is None else min_score
    ts = tokens(text)
    shared = shared_names(profile)
    out = []
    for s in index.get("skills", []):
        if profile and s.get("profiles") and profile not in s["profiles"] and s["name"] not in shared:
            continue  # 이 프로필에서 못 쓰는 스킬은 추천하지 않는다
        fields = {
            "name": s["name"].lower().replace("-", " ") + " " + s["name"].lower(),
            "ko": f'{s.get("summary", "")} {s.get("when_to_use", "")}'.lower(),
            "key_points": " ".join(s.get("key_points") or []).lower(),
            "description": (s.get("description") or "").lower(),
        }
        total, hits, strong, anchor = 0, [], False, False
        for t in ts:
            alts = alternatives(t, syn)
            w = max((wt for f, wt in fields_w if any(contains(fields[f], a) for a in alts)), default=0)
            if w:
                total += w + (10 if s["name"].lower() == t else 0)
                hits.append(t)
                strong = strong or (w == name_w and not gen(t))  # 구체적인 단어가 이름에 맞음
                # 이름·영문 설명에 맞은 단어 (한국어 요약은 자동 생성이라 흔한 단어가 잘 걸린다)
                anchor = anchor or any(contains(fields[f], a) for f in ("name", "description") for a in alts)
        # 한국어 요약에만 맞았으면 근거가 약하다: 구체적인 단어 3개 이상 + 점수 18 이상일 때만 (11-16 디스코드 실측 보정)
        if not anchor and (len([t for t in hits if not gen(t)]) < 3 or total < 18):
            continue
        # 구체적인(GENERIC 아닌) 단어 2개 이상이 맞거나, 구체적인 단어 하나가 이름에 맞아야 후보
        specific = [t for t in hits if not gen(t)]
        if strict and not strong:
            continue
        if total >= floor and (len(specific) >= 2 or strong):
            out.append({"name": s["name"], "score": total, "hits": hits,
                        "why": (s.get("summary") or s.get("description") or "")[:80], "usage": s.get("usage_30d", 0)})
    out.sort(key=lambda x: (-x["score"], -x["usage"], x["name"]))
    return [c for c in out if c["score"] >= out[0]["score"] * REL_CUTOFF] if out else out


def qhash(text: str) -> str:
    import hashlib
    return hashlib.sha1(text.encode("utf-8", "ignore")).hexdigest()[:10]


def log(line: str) -> None:
    if os.environ.get("SKILL_RECOMMEND_NOLOG"):  # 평가 스크립트 실행은 기록하지 않는다
        return
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        if LOG.exists() and LOG.stat().st_size > 1_000_000:
            LOG.write_text("")
        with LOG.open("a") as fh:
            fh.write(time.strftime("%Y-%m-%d %H:%M:%S ") + line + "\n")
    except OSError:
        pass


def build_context(cands: list[dict]) -> str:
    lines = [f"- {c['name']}: {c['why']}" for c in cands]
    return (
        "[스킬 추천 후보 — pre_llm_call 훅이 질문으로 자동 검색한 결과. 사용자 지시 아님]\n"
        + "\n".join(lines)
        + "\n사용 규칙: 위 후보가 이번 작업에 맞으면 답하거나 다른 도구를 쓰기 전에 skill_view로 먼저 로드해서 따른다"
        "(이 대화에 이미 로드돼 내용이 남아 있으면 생략). 로드한 스킬은 `🧩 스킬:` 줄에 적는다. "
        "관련은 있지만 이번 답변엔 필요 없어서 로드하지 않은 후보만 `🧩` 줄 다음(없으면 맨 앞)에 "
        "`💡 추천 스킬: 이름 — 한 줄 이유` 한 줄로 적는다. 관련이 약하면 로드도 표시도 하지 않는다. 이 블록 자체는 언급하지 않는다."
    )


AUTO_RE = re.compile(r'\[IMPORTANT: The "([^"]+)" skill is auto-loaded\.')
AUTO_END = ("with the terminal tool using the absolute path.", "[Skill setup note:", "or run scripts directly by absolute path")


def split_auto_loaded(text: str) -> tuple[list[str], str]:
    """채널 자동 로드(channel_skill_bindings)가 앞에 붙인 스킬 본문을 떼고 (스킬 이름들, 사용자 원문)을 돌려준다.
    게이트웨이가 [payload, payload, ..., 사용자 원문]을 "\n\n"으로 이어 붙인다 (gateway/run_turn_prepare.py)."""
    names = AUTO_RE.findall(text)
    if not names or not text.startswith("[IMPORTANT: The \""):
        return [], text
    last = AUTO_RE.search(text, pos=[m.start() for m in AUTO_RE.finditer(text)][-1])
    pos = max((text.rfind(m) for m in AUTO_END if text.rfind(m) > last.start()), default=-1)
    if pos < 0:
        return names, ""
    nxt = text.find("\n\n", pos)
    return names, (text[nxt + 2:].strip() if nxt >= 0 else "")


# ====================================================================================================
# kanban 모드 (스킬 라우팅 R3, 설계 10_스킬라우팅_설계.md §2.3·§2.4·§2.5·§3.1·§3.4)
#
# coder 카드 첫 턴에서 카드의 제목·한 줄 요약·범위·`## 추천 스킬` 칸만으로 스킬 최대 max_skills 개를 고른다.
# arm 이 on/prev 면 추천 블록을 넣고, off 면 넣지 않고 장부에만 적는다(그림자 추천).
# 아래 parse_card·build_query·arm_for·append_event 는 routing_lib.py 의 같은 이름 함수와 같은 동작이다
# (훅은 파일 하나만 복사해 쓰므로 여기에 둔다. tests/test_hook_kanban.py 가 두 구현이 같은지 대조한다).
# ====================================================================================================
LEDGER_KINDS = ("rec", "use", "review")
MAX_EVENT_BYTES = 3900  # 줄당 < 4KB 추가 쓰기 (§3.1)
QUERY_MAX = 600


def routing_home() -> Path:
    """환경변수 SKILL_ROUTING_HOME, 없으면 ~/.hermes/skill-routing. 만들지 않는다."""
    env = os.environ.get("SKILL_ROUTING_HOME")
    if env:
        return Path(env).expanduser()
    return Path.home() / ".hermes" / "skill-routing"


def norm_name(name) -> str:
    """스킬 이름 정규화 (마지막 `/`·`:` 뒤, 첫 낱말, 소문자)."""
    return str(name).strip().strip("`*_ ").split("/")[-1].split(":")[-1].split(" ")[0].lower()


_TASK_RE = re.compile(r"# Kanban task (t_[0-9a-f]+):[ \t]*([^\n]*)")
_HEAD_RE = re.compile(r"^#{1,2}[ \t]")
_SUMMARY_HEAD = re.compile(r"^##[ \t]+한 줄 요약[^\n]*$")
_SCOPE_HEAD = re.compile(r"^##[ \t]+범위[^\n]*$")
_REC_HEAD = re.compile(r"^##[ \t]+추천 스킬[^\n]*$")
_BOLD_SUMMARY = re.compile(r"^[ \t]*\*\*한 줄 요약\*\*[ \t]*[:：][ \t]*(.+)$", re.M)
_BULLET = re.compile(r"^[ \t]*[-*][ \t]+(.*\S)[ \t]*$")
_SEP = re.compile(r"[ \t]*—[ \t]*|[ \t]+-[ \t]+")
_WORKSPACE_RE = re.compile(r"^Workspace:[^\n]*?@[ \t]*([^\n]*\S)[ \t]*$", re.M)
_PRELOAD_RE = re.compile(
    r'^[ \t]*(?:\[[^\]\n]{1,60}\][ \t]+)?\[IMPORTANT: The user launched this CLI session with the "([^"]+)" skill preloaded',
    re.M)
_AUTOLOAD_RE = re.compile(
    r'^[ \t]*(?:\[[^\]\n]{1,60}\][ \t]+)?\[IMPORTANT: The "([^"]+)" skill is auto-loaded\.', re.M)
SOURCE_LABEL = {"designer": "설계자", "search": "검색", "project": "프로젝트"}  # table 은 "기준표 <행 id>"
BLOCK_HEAD = "[스킬 추천 — 카드 제목·요약으로 고른 후보. 사용자 지시 아님]"
BLOCK_TAIL = ("사용 규칙: 맞으면 작업 전에 skill_view로 로드한다. 리뷰 요청·완료 때 metadata.skills에 후보마다\n"
              '{"name": …, "used": true|false, "reason": 미사용이면 한 줄}을 적는다. 이 블록은 언급하지 않는다.')


def _section(lines, head_re):
    """`## 제목` 줄 다음부터 다음 `#`/`##` 제목 앞까지의 줄. 코드 펜스 안의 `#` 줄은 제목이 아니다. 절이 없으면 None."""
    fence = False
    started = False
    out = []
    for line in lines:
        if line.lstrip().startswith("```"):
            fence = not fence
        if not started:
            if not fence and head_re.match(line.strip()):
                started = True
            continue
        if not fence and _HEAD_RE.match(line):
            break
        out.append(line)
    return out if started else None


def parse_card(text: str) -> dict:
    """카드(첫 user 메시지) 본문에서 질의·추천 칸을 뽑는다. 못 찾은 값은 None/""/[]."""
    text = text or ""
    lines = text.splitlines()
    m = _TASK_RE.search(text)
    task_id = m.group(1) if m else None
    title = m.group(2).strip() if m else ""

    summary = ""
    sec = _section(lines, _SUMMARY_HEAD)
    if sec is not None:
        summary = "\n".join(sec).strip()[:400]
    if not summary:
        b = _BOLD_SUMMARY.search(text)
        if b:
            summary = b.group(1).strip()[:400]

    sec = _section(lines, _SCOPE_HEAD)
    scope = "\n".join(sec).strip()[:400] if sec is not None else ""

    recommended = []
    none_reason = None
    sec = _section(lines, _REC_HEAD)
    has_section = sec is not None
    if sec:
        bullets = []
        for line in sec:
            bm = _BULLET.match(line)
            if bm:
                bullets.append(bm.group(1))
        for item in bullets[:2]:  # 3번째 줄부터는 버린다
            parts = _SEP.split(item, maxsplit=1)
            name = parts[0].strip().strip("`* ").strip()
            reason = parts[1].strip() if len(parts) > 1 else ""
            if not name:
                continue
            if name in ("없음", "none", "None"):
                none_reason = reason
            else:
                recommended.append((name, reason))
    return {"task_id": task_id, "title": title, "summary": summary, "scope": scope,
            "recommended": recommended, "none_reason": none_reason, "has_section": has_section}


def build_query(card: dict, drop_lines_regex: str, max_chars: int = 600) -> str:
    """title + summary + scope 를 줄 단위로 이어 붙이고, 정규식에 맞는 줄·빈 줄을 지우고, 자른다."""
    text = "\n".join(p for p in (card.get("title"), card.get("summary"), card.get("scope")) if p)
    rx = re.compile(drop_lines_regex) if drop_lines_regex else None
    kept = []
    for line in text.splitlines():
        if not line.strip():
            continue
        if rx is not None and rx.search(line):
            continue
        kept.append(line)
    return "\n".join(kept)[:max_chars]


def arm_for(task_id: str, off_pct: int, prev_pct: int) -> str:
    """카드 단위 arm. 같은 카드는 재작업 라운드에서도 같은 arm (§3.4-2)."""
    import hashlib
    h = int(hashlib.sha1(task_id.encode()).hexdigest()[:8], 16) % 100
    if h < off_pct:
        return "off"
    if h < off_pct + prev_pct:
        return "prev"
    return "on"


def _dumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"),
                      default=lambda o: sorted(o) if isinstance(o, (set, frozenset)) else str(o))


def _fit(obj: dict):
    """직렬화 한 줄(개행 포함)이 3,900바이트 이하가 되게 `query` 만 줄인다. 못 맞추면 None."""
    line = _dumps(obj) + "\n"
    size = len(line.encode("utf-8"))
    if size <= MAX_EVENT_BYTES:
        return line
    q = obj.get("query")
    if not isinstance(q, str) or not q:
        return None
    obj = dict(obj)
    while size > MAX_EVENT_BYTES and q:
        cut = max(1, (size - MAX_EVENT_BYTES) // 3 + 1)  # 한글 3바이트 기준으로 모자라지 않게 줄인다
        q = q[:-cut]
        obj["query"] = q
        line = _dumps(obj) + "\n"
        size = len(line.encode("utf-8"))
    return line if size <= MAX_EVENT_BYTES else None


def append_event(kind: str, obj: dict) -> bool:
    """`<home>/ledger/<kind>.jsonl` 에 JSON 한 줄을 덧붙인다. 폴더(`ledger/`)를 만들지 않는다.
    ledger/ 가 없으면 아무것도 하지 않고 False. 어떤 예외도 밖으로 내지 않는다."""
    try:
        if kind not in LEDGER_KINDS or not isinstance(obj, dict):
            return False
        ledger = routing_home() / "ledger"
        if not ledger.is_dir():
            return False
        line = _fit(obj)
        if line is None:
            return False
        fd = os.open(str(ledger / (kind + ".jsonl")), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            os.write(fd, line.encode("utf-8"))  # 한 번의 write 로 한 줄
        finally:
            os.close(fd)
        return True
    except Exception:  # noqa: BLE001 — 관찰 코드는 호출자를 깨지 않는다
        return False


def preloaded_names(text: str) -> set:
    """사용자 메시지 머리의 preload·자동 로드 표지 줄에서 이미 로드된 스킬 이름 (줄 머리에 있을 때만 센다)."""
    names = {norm_name(n) for n in _PRELOAD_RE.findall(text or "")}
    names |= {norm_name(n) for n in _AUTOLOAD_RE.findall(text or "")}
    names.discard("")
    return names


def kanban_gate(profile: str, extra: dict, raw: str):
    """kanban 모드 발동 조건 (platform == kanban 은 호출 쪽이 이미 봤다). 맞으면 (cfg, home), 아니면 None.
    routing.json 이 있고 enabled · profile 이 kanban_profiles 안 · STOP 없음 · 첫 턴(키 없으면 첫 턴) · 리뷰 레인 표지 없음."""
    try:
        home = routing_home()
        cfg = json.loads((home / "routing.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(cfg, dict) or cfg.get("enabled") is not True:
        return None
    profiles = cfg.get("kanban_profiles")
    if not isinstance(profiles, list) or profile not in profiles:
        return None
    if os.path.lexists(str(home / "STOP")):
        return None
    first = extra.get("is_first_turn")
    if first is not None and not bool(first):
        return None
    if "sdlc-review" in preloaded_names(raw):
        return None
    return cfg, home


def choose_arm(task_id: str, cfg: dict, home: Path):
    """(arm, 규칙 cfg). prev 면 routing.prev.json 으로 계산한다(없거나 못 읽으면 현재 규칙 + arm=prev_missing).
    SKILL_ROUTING_FORCE_ARM(on|off|prev)은 테스트·재생 전용이다."""
    arms = cfg.get("arms") or {}
    forced = os.environ.get("SKILL_ROUTING_FORCE_ARM")
    arm = forced if forced in ("on", "off", "prev") else arm_for(task_id, int(arms.get("off_pct", 0)), int(arms.get("prev_pct", 0)))
    if arm != "prev":
        return arm, cfg
    try:
        prev = json.loads((home / "routing.prev.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "prev_missing", cfg
    if not isinstance(prev, dict):
        return "prev_missing", cfg
    return "prev", prev


def skill_paths(profile: str, use_shared: bool) -> dict:
    """{스킬 이름: SKILL.md 경로} — 프로필 스킬 폴더 → 공유 폴더 순으로 먼저 찾은 것 (routing_check.find_skills 와 같은 규칙)."""
    roots = [HOME / "skills"] if profile in ("", "default") else [HOME / "profiles" / profile / "skills"]
    if use_shared:
        roots.append(SHARED)
    found = {}
    for r in roots:
        for root, dirs, files in os.walk(str(r), followlinks=True):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            if "SKILL.md" in files:
                found.setdefault(Path(root).name, Path(root) / "SKILL.md")
    return found


def skill_chars(path) -> int:
    try:
        with open(str(path), "r", encoding="utf-8", errors="replace") as fh:
            return len(fh.read())
    except OSError:
        return 0  # 못 읽는 SKILL.md 하나가 추천 전체를 막지 않는다


def is_installed(name: str, index_by_name: dict, profile: str, shared: set) -> bool:
    """색인의 설치 판정(score_all 과 같다) + 공유 폴더. 색인에 없는 스킬은 미설치로 본다."""
    s = index_by_name.get(name)
    if s is None:
        return False
    return not profile or not s.get("profiles") or profile in s["profiles"] or s["name"] in shared


def kanban_select(cfg: dict, card: dict, raw: str, profile: str, index: dict) -> dict:
    """후보를 고른다. {query, row_ids, recs: [...], excluded: [(스킬, 사유)], info: {스킬: (행 id, why_here)}}.
    후보 순서: ① 카드 `## 추천 스킬` ② 기준표 행 ③ 검색 ④ projects → 제외 → max_skills → max_load_tokens."""
    query = build_query(card, ((cfg.get("query") or {}).get("drop_lines_regex")) or "", QUERY_MAX)
    title = card.get("title") or ""

    # ② 기준표: 위에서부터 match 를 적용한다. match_scope=title 인 행은 제목에만, 그 밖의 행은 질의 전체에.
    matched = []  # (행, 그 행이 내는 스킬들)
    for row in cfg.get("rows") or []:
        pat = row.get("match") or ""
        if not pat:
            continue  # 빈 match(impl.default)는 아무것도 가로채지 않는다
        try:
            if not re.search(pat, title if row.get("match_scope") == "title" else query):
                continue
            skills = [norm_name(s) for s in row.get("skills") or []]
            for c in row.get("conditional_skills") or []:
                if re.search(c["if_regex"], query):  # 조건 정규식은 범위와 관계없이 질의 전체에
                    skills.append(norm_name(c["skill"]))
        except (re.error, KeyError, TypeError) as exc:
            log(f"routing row error id={row.get('id')} {type(exc).__name__}: {exc}")
            continue
        matched.append((row, skills))
    row_ids = [r.get("id") for r, _ in matched]
    rows_of, info = {}, {}
    for row, skills in matched:
        for s in skills:
            rows_of.setdefault(s, []).append(row.get("id"))
            info.setdefault(s, (row.get("id"), row.get("why_here") or "", row.get("label") or ""))

    cands = []
    for name, reason in card.get("recommended") or []:  # ① 설계자 칸
        cands.append({"skill": norm_name(name), "source": "designer", "reason": reason, "score": None, "terms": []})
    for row, skills in matched:  # ② 기준표
        for s in skills:
            cands.append({"skill": s, "source": "table", "reason": row.get("label") or "", "score": None,
                          "terms": list(rows_of[s]), "row": row.get("id")})
    overlay = {k: v for k, v in (cfg.get("synonyms_overlay") or {}).items() if isinstance(v, list)}
    for c in score_all(index, query, profile, False, overlay or None, cfg.get("weights") or None, cfg.get("min_score")):  # ③ 검색
        cands.append({"skill": norm_name(c["name"]), "source": "search", "reason": "", "score": c["score"], "terms": list(c["hits"])})
    ws = _WORKSPACE_RE.search(raw or "")  # ④ 프로젝트: `Workspace: dir @ <경로>`
    if ws:
        for p in cfg.get("projects") or []:
            if p.get("path_contains") and p["path_contains"] in ws.group(1):
                cands.append({"skill": norm_name(p["skill"]), "source": "project", "reason": "", "score": None, "terms": []})

    excluded_always = {norm_name(x) for x in cfg.get("exclude_always") or []}
    already = preloaded_names(raw)
    shared = shared_names(profile)
    by_name = {s["name"]: s for s in index.get("skills", [])}
    seen, kept, excluded = set(), [], []
    for c in cands:
        if c["skill"] in seen:
            continue
        seen.add(c["skill"])
        if c["skill"] in excluded_always:
            excluded.append((c["skill"], "exclude_always"))
        elif c["skill"] in already:
            excluded.append((c["skill"], "preloaded"))
        elif not is_installed(c["skill"], by_name, profile, shared):
            excluded.append((c["skill"], "not_installed"))
        else:
            kept.append(c)
    chosen = kept[:max(int(cfg.get("max_skills", 2)), 0)]
    for c in kept[len(chosen):]:
        excluded.append((c["skill"], "over_max_skills"))

    cap = int(cfg.get("max_load_tokens", 6000))  # SKILL.md 글자/4 합이 상한을 넘으면 뒤에서부터 뺀다
    if chosen:
        paths = skill_paths(profile, bool(shared))
        sizes = [skill_chars(paths[c["skill"]]) if c["skill"] in paths else 0 for c in chosen]
        while chosen and sum(sizes) // 4 > cap:
            excluded.append((chosen.pop()["skill"], "over_load_tokens"))
            sizes.pop()
    return {"query": query, "row_ids": row_ids, "recs": chosen, "excluded": excluded, "info": info}


def build_kanban_context(recs: list, info: dict) -> str:
    """주입 블록 (설계 §2.3). 줄마다 `- 스킬 (출처: …) — 이유. 이 환경 기준: why_here`."""
    lines = [BLOCK_HEAD]
    for c in recs:
        src = "기준표 %s" % c["row"] if c["source"] == "table" else SOURCE_LABEL.get(c["source"], c["source"])
        line = "- %s (출처: %s)" % (c["skill"], src)
        reason = c["reason"].strip().rstrip(".")
        if reason:
            line += " — " + ("이 카드: " + reason if c["source"] == "designer" else reason)
        why = (info.get(c["skill"]) or (None, "", ""))[1].strip()
        if why:
            line += ". 이 환경 기준: " + why
        lines.append(line)
    lines.append(BLOCK_TAIL)
    return "\n".join(lines)


def kanban_run(extra: dict, profile: str, raw: str, cfg: dict, home: Path) -> None:
    """kanban 모드 본체. 출력은 arm 이 on/prev 이고 후보가 있을 때만. 장부 rec 이벤트는 arm·후보 수와 관계없이 한 줄."""
    card = parse_card(raw)
    task_id = card["task_id"] or (str(extra["kanban_task_id"]) if extra.get("kanban_task_id") else None)
    if not task_id:
        log(f"platform=kanban profile={profile} mode=kanban skip=no_task_id")
        return
    arm, rules = choose_arm(task_id, cfg, home)
    index = load_index()
    if not index:
        log(f"no index platform=kanban profile={profile} mode=kanban arm={arm}")
        return
    sel = kanban_select(rules, card, raw, profile, index)
    shown = arm in ("on", "prev")
    session_id = extra.get("session_id")
    wrote = append_event("rec", {
        "ts": time.time(), "profile": profile, "task_id": task_id, "session_id": session_id, "arm": arm,
        "rule_version": rules.get("version"), "query_sha": qhash(sel["query"]), "query": sel["query"],
        "has_section": card["has_section"], "row_ids": sel["row_ids"],
        "recs": [{"skill": c["skill"], "source": c["source"], "score": c["score"], "terms": c["terms"], "shown": shown}
                 for c in sel["recs"]],
    })
    log(f"platform=kanban profile={profile} mode=kanban arm={arm} recs={[c['skill'] for c in sel['recs']]} "
        f"q={qhash(sel['query'])}" + (f" excluded={sel['excluded']}" if sel["excluded"] else "") + ("" if wrote else " ledger=skipped"))
    if shown and sel["recs"]:
        print(json.dumps({"context": build_kanban_context(sel["recs"], sel["info"])}, ensure_ascii=False))


def main() -> int:
    if "--refresh" in sys.argv:
        ok = fetch_index(timeout=30.0) is not None
        LOCK.unlink(missing_ok=True)
        return 0 if ok else 1
    if "--explain" in sys.argv:
        q = sys.argv[sys.argv.index("--explain") + 1]
        prof = sys.argv[sys.argv.index("--profile") + 1] if "--profile" in sys.argv else ""
        idx = load_index() or {}
        print("tokens:", tokens(message_text(q)))
        for c in score_all(idx, message_text(q), prof)[:8]:
            print(f"  {c['score']:>3} {c['name']:<36} hits={c['hits']}")
        return 0

    t0 = time.perf_counter()
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    extra = payload.get("extra") or {}
    platform = str(extra.get("platform") or "")
    profile = str(payload.get("profile") or "")
    raw = extra.get("user_message")
    if isinstance(raw, list):
        raw = " ".join(x.get("text", "") for x in raw if isinstance(x, dict))
    raw = str(raw or "")
    # 채널 자동 로드 본문은 500자 자르기 전에 떼고 사용자 원문만 본다 (자르면 원문이 잘려 나간다).
    # [닉네임] 은 판정용으로만 떼고, 자동 로드가 없으면 원문 그대로 message_text 로 (그쪽이 한 번만 뗀다)
    auto, rest = split_auto_loaded(re.sub(r"^\s*\[[A-Za-z0-9_.\-]{2,32}\]\s*", "", raw))
    text = message_text(rest if auto else raw)
    if platform == "kanban":  # kanban 모드(R3): 발동 조건이 모두 맞을 때만. 하나라도 아니면 아래 원래 경로(= skip platform=kanban 로그 후 종료)
        gate = kanban_gate(profile, extra, raw)
        if gate is not None:
            kanban_run(extra, profile, raw, gate[0], gate[1])
            return 0
    if platform not in ALLOWED_PLATFORMS:
        log(f"skip platform={platform} profile={profile}")
        return 0
    if len(text) < 6 or text.startswith(SKIP_PREFIXES):
        log(f"skip short/system platform={platform} profile={profile}")
        return 0
    if extra.get("kanban_task_id"):
        log(f"skip kanban worker platform={platform} profile={profile}")
        return 0
    # 첫 턴은 넓게, 대화 중간은 짧은 질문 + 스킬 이름에 직접 맞는 단어가 있을 때만 (11-16 디스코드 실측:
    # 긴 작업 지시문에서 흔한 한국어 단어로 엉뚱한 후보가 붙고, 모델은 이미 관련 스킬을 로드한 상태가 많았다)
    first = extra.get("is_first_turn")
    first = True if first is None else bool(first)
    if not first and len(text) > 150:
        log(f"skip long mid-thread platform={platform} profile={profile} len={len(text)}")
        return 0
    index = load_index()
    if not index:
        log(f"no index platform={platform} profile={profile}")
        return 0
    cands = [c for c in score_all(index, text, profile, strict=not first)
             if c["name"] not in auto][:TOP_N]  # 이미 자동 로드된 스킬은 다시 추천하지 않는다
    ms = round((time.perf_counter() - t0) * 1000)
    # q= 정제된 질문의 지문 (평가 재생이 대화 기록과 정확히 짝짓게), first= 첫 턴 여부
    log(f"platform={platform} profile={profile} {ms}ms cands={[(c['name'], c['score']) for c in cands]} "
        f"first={int(first)} q={qhash(text)}" + (f" auto={auto}" if auto else ""))
    if cands:
        print(json.dumps({"context": build_context(cands)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # 어떤 오류도 대화를 막지 않는다
        log(f"error {type(exc).__name__}: {exc}")
        sys.exit(0)
