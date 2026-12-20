# hermes-ops

[Hermes Agent](https://github.com/NousResearch/hermes-agent)로 Discord 봇 4개를 역할별로 나눠 돌린 개인 운영 기록이다. reviewer가 설계하고 coder가 구현하면 reviewer가 리뷰하는 왕복을 kanban 보드로 자동으로 돌린다.

> Ops notes (Korean) for four Hermes Agent Discord bots split by role, sharing one gateway and a kanban loop of design, implementation and review.

**그대로 쓰는 템플릿이 아니다.** 2026-09~12에 한 사람의 환경(macOS, Hermes v0.21~v0.23)에서 확인한 값이다.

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

| 봇 | 모델 | 맡는 일 |
|---|---|---|
| 🧠 reviewer | claude-opus-5-5 | 설계, 카드 만들기, 리뷰 |
| 🛠️ coder | claude-sonnet-5-5 | 구현과 테스트, 증거를 붙여 리뷰 요청 |
| 🙋‍♂️ helper | claude-sonnet-5-5 | 가벼운 질문과 정리 |
| 🔎 fable | claude-fable-5-2 | 제출이나 배포 전 마지막 확인 |

제출, 배포, 재시작 같은 최종 결정은 사용자가 한다.

## 배운 것

- 문장 규칙만으로는 안 지켜지는 실수가 있다. 리뷰어가 코드를 직접 쓰는 것과 실행하지 않은 명령을 했다고 적는 것은 플러그인(role-guard, evidence-gate)으로 검사한다.
- 새 검사는 먼저 경고만 하면서 오탐을 재고, 충분히 낮을 때 막기로 바꾼다.
- 스킬이 커지면 매 호출이 무거워진다. 본문은 짧게 두고 자세한 내용은 references로 뺀다.
- 숫자는 쓰기 전에 확인하고, 답변 끝에 「전제와 근거」를 붙인다.

수치와 이유는 `docs/05_결정기록.md`에 있다.

## 문서

| 문서 | 내용 |
|---|---|
| `docs/00_시스템지도.md` | 처음이면 이것부터 |
| `docs/01_운영구조.md` | 구조와 설정 |
| `docs/03_runbook.md` | 점검, 장애 대응, 스냅샷 동기화 |
| `docs/05_결정기록.md` | 왜 이렇게 했나 |
| `souls/`, `skills/` | 봇 역할 규칙과 자작 스킬 스냅샷 |

그 밖에 프로젝트 연결(`02`), 지표(`04`), 이슈(`06`), 최종점검(`07`), 대시보드 설계(`08`) 문서가 `docs/`에 있다. **`souls/`의 SOUL을 원본에 다시 복사하면 안 된다.** ID를 자리표시자로 바꿔 두어서 알림이 깨진다.

## License

MIT
