# hermes-ops

[Hermes Agent](https://github.com/NousResearch/hermes-agent)로 Discord 봇 4개를 역할별로 나눠 운영한 기록.

> Ops notes (Korean) for role-split Hermes Agent Discord bots: a kanban loop of design, implementation and review, an independent final check by a different model, and the final decision left to the user.

## 운영 흐름

```mermaid
flowchart LR
    U(["🙋 사용자<br/>요청"]) --> R

    subgraph LOOP["📋 kanban 왕복"]
        direction LR
        R["🧠 reviewer<br/>설계"] -->|카드| C["🛠️ coder<br/>구현"]
        C -->|증거 첨부<br/>리뷰 요청| RV["🧠 reviewer<br/>리뷰"]
        RV -->|반려<br/>최대 3회| C
    end

    RV -->|승인| F["🔎 fable<br/>최종점검"]
    F -->|결정용 보고서| D(["🙋 사용자<br/>결정"])
    RV -.->|점검 생략| D
```

| 단계 | 담당 | 하는 일 | 다음 단계로 가는 조건 |
|---|---|---|---|
| 1. 설계 | reviewer | 목표, 범위, 수치로 된 완료 기준을 카드에 적는다 | 구현 카드가 연결됨 |
| 2. 구현 | coder | 구현하고 완료 기준을 실제로 실행한다 | 실행 결과를 증거로 붙여 리뷰 요청 |
| 3. 리뷰 | reviewer | diff를 보고 검증을 다시 돌린다 | 승인, 반려(최대 3회), 재설계 중 하나 |
| 4. 최종점검 | fable | 다른 모델로 핵심 수치를 처음부터 다시 계산한다 | 결정용 보고서 |
| 5. 결정 | 사용자 | 제출, 배포, 종료를 정한다 | — |

## 역할 구분

| 구분 | 봇 (모델) | 맡는 일 | 하지 않는 일 |
|---|---|---|---|
| 왕복 | 🧠 reviewer (Opus 5.5) | 설계, 리뷰 | 코드를 직접 많이 쓰기 |
| 왕복 | 🛠️ coder (Sonnet 5.5) | 구현, 테스트 | 스스로 승인하기 |
| 독립 점검 | 🔎 fable (Fable 5.2) | 제출, 배포 전 최종점검 | 코드 수정, 리뷰 요청, 결정 |
| 보조 | 🙋‍♂️ helper (Sonnet 5.5) | 가벼운 질문과 정리 | 큰 구현 |

fable은 왕복 밖에 둔다. 설계하고 리뷰한 모델과 같은 가정을 공유하지 않도록 다른 모델이 따로 검증한다. reviewer 승인은 "기준을 확인했다"는 뜻이고, fable 통과도 승인이 아니다. 결정은 사용자만 한다.

## 운영 원칙

- 규칙은 문장보다 검사 코드가 확실하다. 리뷰어의 직접 코딩(role-guard)과 미실행 명령 보고(evidence-gate)는 플러그인으로 잡는다.
- 새 검사는 경고만 하면서 오탐을 잰 뒤 막는다. role-guard는 오탐 0건을 확인하고 막기로 바꿨다.
- 감시와 보고는 토큰을 쓰지 않는 cron이 #알림 채널로 보낸다.
- 스킬 본문은 짧게, 자세한 내용은 references로 뺀다.

## 문서

| 문서 | 내용 |
|---|---|
| [`docs/00_시스템지도.md`](docs/00_시스템지도.md) | 전체 그림 (처음이면 여기부터) |
| [`docs/01_운영구조.md`](docs/01_운영구조.md) | 구조, 설정, 파이프라인 |
| [`docs/03_runbook.md`](docs/03_runbook.md) | 점검과 장애 대응 |
| [`docs/05_결정기록.md`](docs/05_결정기록.md) | 결정과 근거 |
| [`docs/07_최종점검.md`](docs/07_최종점검.md) | fable 최종점검 |

## License

MIT
