# hermes-ops

[Hermes Agent](https://github.com/NousResearch/hermes-agent)로 Discord 봇 4개를 역할별로 나눠 돌린 개인 운영 기록이다. 맥 한 대에서 게이트웨이 하나가 봇 4개를 함께 돌리고, 설계에서 구현, 리뷰로 이어지는 왕복은 kanban 보드로 자동으로 돌린다. 특정 프로젝트와 상관없는 운영 구조, 안전장치, 그 과정에서 내린 결정을 모아 두었다.

> Ops notes (Korean) for four Hermes Agent Discord bots split by role (Opus for design and review, Sonnet for implementation, Fable for final checks), sharing one gateway and a kanban loop of design, implementation and review. Includes role prompts, guard plugins' decision records, custom skills and upstream bug reports.

**그대로 쓰는 템플릿이 아니다.** 2026-09~12에 한 사람의 환경(macOS, Hermes v0.21~v0.23)에서 확인한 값이다. 가져다 쓸 때는 자기 환경에서 다시 확인한다.

## 구조

```mermaid
flowchart LR
    U(["🙋 사용자"])
    CRON["⏰ cron 감시"] --> A["🔔 #알림"] --> U

    subgraph GW["🖥️ 게이트웨이 1개 — 봇 4개"]
        direction TB
        R["🧠 reviewer<br/>설계·리뷰"]
        H["🙋‍♂️ helper<br/>가벼운 일"]
        FB["🔎 fable<br/>마지막 확인"]
        K["🛠️ coder<br/>구현"]
    end

    CARD[("📋 kanban 카드")]

    U <-->|Discord| GW
    R <-->|"① 카드 만들기<br/>④ 승인·반려"| CARD
    CARD <-->|"② 일 받기<br/>③ 리뷰 요청"| K
```

| 봇 | 모델 (추론 강도) | 하는 일 | 하지 않는 일 |
|---|---|---|---|
| 🧠 reviewer | claude-opus-5-5 (high) | 설계, 카드 만들기, 리뷰 | 코드를 직접 많이 쓰기 |
| 🛠️ coder | claude-sonnet-5-5 (high) | 구현과 테스트, 증거를 붙여 리뷰 요청 | 스스로 승인하기 |
| 🙋‍♂️ helper | claude-sonnet-5-5 (medium) | 가벼운 질문과 정리 | 큰 구현 |
| 🔎 fable | claude-fable-5-2 (high) | 제출이나 배포 전 마지막 확인 | 결정하기 |

봇의 역할은 각자의 `SOUL.md`에, 프로젝트 규칙은 프로젝트 폴더의 `AGENTS.md`에 둔다. 그래서 프로젝트가 바뀌어도 봇을 새로 만들지 않는다.

## 일이 도는 방식

1. 사용자가 Discord에서 reviewer에게 일을 맡긴다.
2. reviewer가 목표, 합격 기준, 범위를 적은 카드를 만든다.
3. coder가 카드를 받아 구현하고, 실행한 명령과 결과를 증거로 붙여 리뷰를 요청한다.
4. reviewer가 승인하거나 이유를 적어 반려한다. 반려는 최대 2번이다.
5. 결과는 카드를 시킨 Discord 대화로 알림이 온다. 제출, 배포, 재시작은 사용자가 정한다.

감시와 보고는 토큰을 쓰지 않는 cron이 #알림 채널로 보낸다.

## 안전장치

SOUL에 문장으로 적은 규칙만으로는 지켜지지 않는 실수가 있어서, 플러그인으로 봇의 실제 행동을 검사한다. 새 검사는 먼저 경고만 하면서 오탐을 재고, 충분히 낮아지면 막기로 바꾼다.

| 장치 | 막는 실수 | 상태 |
|---|---|---|
| role-guard | reviewer가 코드를 직접 많이 쓰는 것 | 막기. 3일 관찰에서 잘못 막을 뻔한 일 0건 |
| evidence-gate | coder가 실행하지 않은 명령을 했다고 적는 것 | 경고만. 막을 뻔한 비율 46%에서 26%로 내려감 |
| skill-label-guard | 불러오지 않은 스킬을 썼다고 적는 것 | 고쳐서 내보냄 |
| 누출 점검 | ID, 키, 진행 중인 프로젝트 내용의 공개 | 이 저장소에 커밋할 때마다 검사 |

## 운영하며 배운 것

| 배운 것 | 근거 |
|---|---|
| 규칙을 강하게 적어도 모델에 따라 안 지켜진다 | 가벼운 모델은 쓰지 않은 스킬을 썼다고 60번 중 10번 적었다. 모델을 바꾸고 검증 플러그인을 넣자 0 (D21) |
| 역할 위반은 대화 중의 작은 작업에서 나온다 | reviewer가 쓴 코드 174회 중 159회가 대화 중에 만든 운영 스크립트였다 (D23) |
| 증거는 글자 그대로 대조해야 한다 | "같은 명령" 같은 요약을 미실행으로 보자 막을 뻔한 비율이 46%에서 26%로 (D38) |
| 스킬은 커질수록 매 호출을 무겁게 한다 | 리뷰마다 붙는 스킬이 9천 자에서 1만 8천 자로 불어 있었다. references로 옮겨 9.6천 자로 (D42) |
| 숫자는 쓰기 전에 확인한다 | reviewer 답변의 4~7%가 나중에 스스로 고친 내용이었다. 답변 끝에 「전제와 근거」를 붙인다 (D33) |
| 추론 강도를 올려도 반려율은 그대로였다 | coder medium과 xhigh의 반려율이 0.22와 0.20 (D30) |

괄호의 D 번호는 `docs/05_결정기록.md`의 행이다. 결정마다 이유와 기각한 대안이 같이 있다.

## 문서

| 문서 | 내용 |
|---|---|
| `docs/00_시스템지도.md` | 처음이면 이것부터. 그림과 쉬운 설명 |
| `docs/01_운영구조.md` | 봇, 설정, 규칙 층, 파이프라인 |
| `docs/02_프로젝트_연결.md` | 새 프로젝트 붙이기 |
| `docs/03_runbook.md` | 정기 점검, 업데이트, 장애 대응, 스냅샷 동기화 |
| `docs/04_운영지표.md` | 지표 정의와 기록 |
| `docs/05_결정기록.md` | 왜 이렇게 했나 |
| `docs/06_이슈.md` | 미해결 이슈 |
| `docs/07_최종점검.md` | fable-bot의 최종점검 흐름 |
| `docs/08_통합대시보드_설계.md` | 통합 대시보드 설계 |
| `souls/`, `skills/` | 봇 역할 규칙과 자작 스킬 스냅샷 |
| `scripts/`, `issue_drafts/` | 보드 지표와 동기화 스크립트, upstream 제보 원문 |

**`souls/`의 SOUL을 원본에 다시 복사하면 안 된다.** ID를 자리표시자로 바꿔 두어서 알림이 깨진다.

## License

MIT
