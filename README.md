# hermes-ops

[Hermes Agent](https://github.com/NousResearch/hermes-agent) 하나로 Discord 봇 4개를 역할별 모델로 돌린 개인 운영 기록이다. 봇은 설계·리뷰, 구현, 보조, 최종점검을 하나씩 맡고, 설계에서 구현, 리뷰로 이어지는 왕복은 kanban 보드로 자동으로 돌린다. 특정 프로젝트와 상관없는 운영 구조만 여기 둔다.

> Personal ops notes (Korean) for running four Hermes Agent Discord bots split by role: Opus for design and review, Sonnet for implementation and light work, and Fable for independent final checks. The bots share one multiplexed gateway and a kanban loop of design, implementation and review. The repo includes the SOUL.md role prompts, the custom skills the bots built up, a kanban metrics script, and upstream bug reports found along the way.

**그대로 쓰는 템플릿이 아니다.** 설정값과 수치는 2026-09~11에 한 사람의 환경(macOS, Hermes v0.21.4~v0.23.6)에서 확인한 것이다. 가져다 쓸 때는 `docs/01_운영구조.md`에서 구조를, `docs/05_결정기록.md`에서 이유를 보고 자기 환경에서 다시 확인한다.

| 먼저 볼 것 | |
|---|---|
| 처음이면 이것부터 | `docs/00_시스템지도.md` — 그림 한 장과 쉬운 설명 |
| 구조 한눈에 | `docs/01_운영구조.md` §1~§2 (mermaid 그림) |
| 왜 이렇게 했나 | `docs/05_결정기록.md` |
| 실제로 무슨 문제가 있었나 | `docs/06_이슈.md`, `docs/04_운영지표.md` §3 |
| 봇 역할 프롬프트 | `souls/` |
| 최종점검 (fable-bot) | `docs/07_최종점검.md` |

| 문서 | 내용 | 언제 보나 |
|---|---|---|
| `docs/01_운영구조.md` | 봇, 런타임, 설정, 규칙 층, 파이프라인, 검증 | 구조를 이해하거나 바꿀 때 |
| `docs/02_프로젝트_연결.md` | 새 프로젝트 붙이기, cwd 선택지, AGENTS 템플릿 | 프로젝트 추가·전환 |
| `docs/03_runbook.md` | 정기 점검, 모델 교체, 업데이트 후 할 일, 규칙 수정, 태스크 이상, 되돌리기, 봇 장애 1차 진단(R9) | 작업할 때 체크리스트 |
| `docs/04_운영지표.md` | 지표 정의, 기준선, 기록표 | 주간 점검 |
| `docs/05_결정기록.md` | 왜 이 구조인가 (D1~) | 구조를 바꾸고 싶을 때 |
| `docs/06_이슈.md` | 미해결 이슈. 인증 만료, Discord 끊김, 네트워크 문제도 있다 | 점검·장애 |
| `docs/07_최종점검.md` | fable-bot(Fable 5.2)이 최종점검을 맡는 구조와 흐름, 보고서 형식, 검증 | 제출·배포 전 |
| `docs/08_통합대시보드_설계.md` | 프로젝트 중심 통합 대시보드 설계서. Next.js + FastAPI, Docker + Kubernetes | 대시보드 구축·변경 |
| `projects/example.md` | 프로젝트 연결 정보 양식. 실제 `projects/<이름>.md`는 로컬에만 둔다(`.gitignore`) | 프로젝트 추가 |
| `issue_drafts/` | Hermes upstream 제보 원문 (#127651, #127652 제출됨) | 제보할 때 |
| `scripts/kanban_set_effort.py` | 태스크 하나의 추론 강도를 지정하거나 해제한다. CLI에는 없는 기능이다 | 특정 태스크 추론 강도 조정. 최종점검은 fable-bot으로 옮겼다 |
| `scripts/kanban_metrics.py` | 보드 지표 (읽기 전용) | `python3 scripts/kanban_metrics.py --days 7` |
| `skills/` | 운영용 자작 스킬 스냅샷 (원본은 `~/.hermes`) | 백업·다른 PC 이전 |
| `souls/` | 봇 4개의 SOUL.md 스냅샷. 개인 ID는 자리표시자로 바꿨다 | 역할 규칙 원문 확인 |
| `scripts/sync_skills.py` | 스킬, SOUL, 운영 스크립트를 복사하고 ID 치환과 공개 보류 처리를 한 뒤 저장소 전체에서 개인정보를 검사한다. 원본이 하나라도 없으면 아무것도 바꾸지 않고 멈춘다 | 스킬이 바뀐 뒤 커밋 전 |
| `scripts/hermes/` | 운영 스크립트 스냅샷: `kanban_wake.py`(대기 카드 깨우기), `skill_recommend.py`(스킬 추천 훅) | `docs/01_운영구조.md` §3.1, §5.7 |

## 스킬·SOUL 동기화

원본은 항상 `~/.hermes` 쪽이다. Hermes가 스킬을 계속 고치기 때문이다. 저장소에 있는 건 스냅샷이다.

```bash
python3 scripts/sync_skills.py   # 복사 + 검사. exit 1이면 커밋하지 않는다
git add -A && git commit -m "skills sync" && git push
```

| 저장소 경로 | 원본 | 용도 |
|---|---|---|
| `skills/default/hermes-multi-profile-bot-fleet` | `~/.hermes/skills/devops/…` | 봇 fleet 운영 전반 (게이트웨이, 리뷰 루프, 알림) |
| `skills/reviewer-bot/kanban-*` (4개) | `profiles/reviewer-bot/skills/…` | 태스크 위임, 검증 분석, 오케스트레이션 |
| `scripts/hermes/` | `~/.hermes/scripts/kanban_wake.py`·`_notify.py`, `~/.hermes/hooks/skill_recommend.py` | 대기 카드 깨우기, 스킬 추천 훅 (ID 치환) |

coder-bot의 `shared-thread-scope-discipline`은 11-04에 원본이 보관(`.archive`)돼서 스냅샷에서 뺐다.

SOUL을 복사할 때 ID는 `<@USER_ID>`, `<ID>`, `<USER_NAME>`으로 바뀐다. 원본은 바뀌지 않는다. 추가 치환어, 금지어, 공개용 문구 치환은 git에서 제외한 `scripts/redact_local.txt`, `scripts/pii_local.txt`, `scripts/public_subs_local.txt`에 둔다. **저장소의 SOUL을 원본에 다시 복사하면 안 된다.** 알림이 깨진다.

특정 프로젝트 전용 스킬과 Hermes 기본·허브 스킬은 넣지 않는다. 진행 중인 프로젝트 사례가 많은 파일은 `WITHHOLD`로 처리해 안내문만 올리고, 프로젝트가 끝나면 해제한다. 다른 PC로 옮길 때는 각 폴더를 원본 경로에 복사한다.

규칙 파일(SOUL.md, AGENTS.md)은 각자 제자리에 있고, 이 문서들은 그 내용을 요약하고 설명할 뿐이다. 둘이 다르면 규칙 파일을 따른다.

날짜별 변경 기록(`docs/변경이력.md`)에는 백업 경로가 들어 있어서 로컬에만 둔다.

## License

MIT — `LICENSE`.
