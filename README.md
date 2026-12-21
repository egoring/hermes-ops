# hermes-ops

[Hermes Agent](https://github.com/NousResearch/hermes-agent)로 Discord 봇 4개를 역할별로 나눠 운영한 기록.

> Ops notes (Korean) for role-split Hermes Agent Discord bots: a kanban loop of design, implementation and review, an independent final check by a different model, and the final decision left to the user.

## 역할

| 봇 | 구분 | 모델 | 맡는 때 | 하지 않는 일 |
|---|---|---|---|---|
| 🧠 reviewer | 왕복 (설계, 리뷰) | Opus 5.5, 추론 high | 구조를 바꾸는 설계, coder가 막힌 어려운 버그, 리뷰 요청 | 제품 코드와 무인 실행 스크립트 작성. 🟡🟢만으로 반려 |
| 🛠️ coder | 왕복 (구현) | Sonnet 5.5, 추론 high | 일상 구현, 리팩터링, 테스트. 일의 대부분 | 스펙을 바꿔 해석하기, 스스로 승인, 제출이나 배포 |
| 🔎 auditor | 독립 점검 | Fable 5.2, 추론 high | 제출이나 배포 직전에 사용자가 최종점검을 부를 때 | 코드 수정, 구현 카드 만들기, 결정 |
| 🙋‍♂️ helper | 보조 | Sonnet 5.5, 추론 medium | 짧은 질문, 오류 메시지 찾기, 요약, 파일 정리 같은 잡일 카드 | 코드 작성, 벤치 실행, 설계 판단 |

| 봇 | 하는 일 | 넘길 때 | 지키는 장치 |
|---|---|---|---|
| 🧠 reviewer | 목표, 범위, 합격 명령을 카드에 적어 coder에게 배정한다. 리뷰 때는 diff를 읽고 검증을 직접 다시 돌린 뒤 지적을 🔴🟡🟢로 나눈다 | 반려가 2회를 넘기면 스펙을 다시 설계하거나 사용자에게 묻는다 | role-guard: 한 세션에서 코드 파일 3개 이상을 고치거나 150줄 이상을 더하면 Discord에서는 사용자에게 묻고 kanban에서는 막는다 |
| 🛠️ coder | 상위 카드의 스펙대로 구현하고 합격 명령을 실제로 실행한다. 종료 코드와 수치를 붙여 리뷰를 요청한다 | 가설을 여러 번 세워도 안 풀리면 시도한 것을 정리해 reviewer에게 넘긴다 | evidence-gate: 보고한 명령이 실제로 실행됐는지 대조한다 (지금은 경고만) |
| 🔎 auditor | 핵심 수치를 처음부터 다시 계산한다. 기준별 충족 여부, 결함, 확인하지 못한 것, 진행할 때의 위험을 결정용 보고서로 낸다 | 고칠 것이 있으면 증거를 붙여 누가 고칠지 권한다 | 설계와 리뷰를 한 모델과 다른 모델이라 같은 가정을 공유하지 않는다 |
| 🙋‍♂️ helper | 바로 짧게 답한다. 잡일 카드는 카드에 이름이 적힌 파일만 옮기고 커밋한다 | 코드는 coder에게, 설계와 원인 분석은 reviewer에게 넘긴다 | 커밋은 카드에 적힌 경로만, 삭제는 이름이 적힌 항목만 한다 |

auditor의 봇 이름은 `fable-bot`이다. reviewer 승인도 auditor 통과도 결정이 아니며, 제출, 배포, 종료는 사용자만 정한다. 네 봇 모두 일이 끝나거나 막히면 Discord에서 사용자를 멘션한다.

## 운영 흐름

```mermaid
flowchart TB
    U(["🙋 사용자 요청"]) --> LOOP

    subgraph LOOP["📋 kanban 왕복"]
        direction LR
        R["🧠 reviewer<br/>설계"] -->|카드| C["🛠️ coder<br/>구현"]
        C -->|증거 첨부<br/>리뷰 요청| RV["🧠 reviewer<br/>리뷰"]
        RV -->|반려<br/>최대 2회| C
    end

    LOOP -->|승인| F["🔎 auditor<br/>최종점검"]
    F -->|결정용 보고서| D(["🙋 사용자 결정"])
    LOOP -.->|점검 생략| D
```

| 단계 | 담당 | 하는 일 | 규칙 |
|---|---|---|---|
| 1. 설계 | reviewer | 목표, 범위, 합격 기준을 카드에 적어 coder에게 배정 | 합격 기준은 실행할 명령과 기대 종료 코드로 쓴다 |
| 2. 구현 | coder | 구현하고 합격 기준을 실제로 실행한 뒤 증거를 붙여 리뷰 요청 | 기준을 혼자 바꾸지 않는다. 막히면 멈추고 묻는다 |
| 3. 리뷰 | reviewer | diff 확인, 검증 재실행, 결정용 요약 작성 | 🔴가 있을 때만 반려하고 최대 2회. 넘으면 재설계 |
| 4. 최종점검 | auditor | 핵심 수치를 처음부터 다시 계산해 결정용 보고서 작성 | 되돌리기 어려운 결정 직전에만 한다 |
| 5. 결정 | 사용자 | 제출, 배포, 종료를 정해 지시 | 기준 미달로 진행하면 override로 기록한다 |

리뷰 지적은 🔴 필수(반려), 🟡 권장(승인 후 메모), 🟢 참고로 나눈다. 작은 요청은 카드 없이 처리한다. 리뷰만 필요하면 reviewer가 바로 보고, 일상 구현은 coder가, 짧은 질문은 helper가 맡는다.

## 알림

| 어디 | 무엇 |
|---|---|
| 카드를 시킨 Discord 대화 | 카드 완료, 막힘, 리뷰 결과 |
| #알림 채널 | cron 감시와 비용 보고 (토큰을 쓰지 않음) |

## 운영 원칙

- 규칙은 문장보다 검사 코드가 확실하다. 리뷰어의 직접 코딩(role-guard)과 미실행 명령 보고(evidence-gate)는 플러그인으로 잡는다.
- 새 검사는 경고만 하면서 오탐을 잰 뒤 막는다.
- 스킬 본문은 짧게, 자세한 내용은 references로 뺀다.

## 문서

| 문서 | 내용 |
|---|---|
| [`docs/00_시스템지도.md`](docs/00_시스템지도.md) | 전체 그림 (처음이면 여기부터) |
| [`docs/01_운영구조.md`](docs/01_운영구조.md) | 구조, 설정, 파이프라인 |
| [`docs/03_runbook.md`](docs/03_runbook.md) | 점검과 장애 대응 |
| [`docs/05_결정기록.md`](docs/05_결정기록.md) | 결정과 근거 |
| [`docs/07_최종점검.md`](docs/07_최종점검.md) | auditor 최종점검 |

## License

MIT
