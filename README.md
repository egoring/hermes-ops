# hermes-ops

[Hermes Agent](https://github.com/NousResearch/hermes-agent)로 Discord 봇 4개를 역할별로 나눠 운영한 기록.

> Ops notes (Korean) for four role-split Hermes Agent Discord bots running a kanban loop of design, implementation and review.

## 핵심

- **봇 4개, 게이트웨이 1개**: 맥 한 대에서 설계, 구현, 보조, 최종점검 봇을 함께 돌린다.
- **kanban 왕복 자동화**: reviewer가 카드를 만들고 coder가 구현하면 reviewer가 리뷰한다.
- **행동 검사 플러그인**: 규칙 문장만으로 못 막는 실수를 플러그인으로 잡는다.
- **최종 결정은 사람**: 제출, 배포, 재시작은 사용자가 정한다.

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

| 봇 | 모델 | 역할 |
|---|---|---|
| 🧠 reviewer | claude-opus-5-5 | 설계, 리뷰 |
| 🛠️ coder | claude-sonnet-5-5 | 구현, 테스트 |
| 🙋‍♂️ helper | claude-sonnet-5-5 | 가벼운 일 |
| 🔎 fable | claude-fable-5-2 | 최종점검 |

## 결과

| 항목 | 결과 |
|---|---|
| 리뷰어의 직접 코딩 차단 (role-guard) | 잘못 막은 일 0건 |
| 미실행 명령 보고 감지 (evidence-gate) | 막을 뻔한 비율 46%에서 26% |
| 쓰지 않은 스킬 표기 | 60번 중 10번에서 0번 |
| 리뷰 스킬 크기 | 1만 8천 자에서 9.6천 자 |

## 배운 것

- 규칙은 문장보다 검사 코드가 확실하다.
- 새 검사는 경고만 하면서 오탐을 잰 뒤 막는다.
- 스킬 본문은 짧게, 자세한 내용은 references로 뺀다.
- 숫자는 확인한 뒤에 쓴다.

## 문서

| 문서 | 내용 |
|---|---|
| [`docs/00_시스템지도.md`](docs/00_시스템지도.md) | 전체 그림 (처음이면 여기부터) |
| [`docs/01_운영구조.md`](docs/01_운영구조.md) | 구조와 설정 |
| [`docs/03_runbook.md`](docs/03_runbook.md) | 점검과 장애 대응 |
| [`docs/05_결정기록.md`](docs/05_결정기록.md) | 결정과 근거 |

나머지 문서와 `souls/`, `skills/`, `scripts/`는 [`docs/`](docs/)와 저장소 폴더에 있다.

## License

MIT
