# hermes-ops

[Hermes Agent](https://github.com/NousResearch/hermes-agent)로 Discord 봇 4개를 역할별로 나눠 운영한 기록.

> Ops notes (Korean) for role-split Hermes Agent Discord bots: a kanban loop of design, implementation and review, an independent final check by a different model, and the final decision left to the user.

## 역할

<table>
<tr>
<td valign="top">
<b>🧠 reviewer</b><br>
<sub>Opus 5.6 | kanban 왕복</sub><br><br>
✅ 하는 일: 설계, 리뷰, 어려운 버그<br>
📦 내놓는 것: 설계 카드, 리뷰 결과<br>
↪️ 넘길 때: 반려 2회 넘으면 재설계<br>
🚫 안 하는 일: 구현, 🟡🟢만으로 반려<br>
🛡️ 장치: role-guard (막기)<br>
<img width="380" height="1" alt="">
</td>
<td valign="top">
<b>🛠️ coder</b><br>
<sub>Sonnet 5.6 | kanban 왕복</sub><br><br>
✅ 하는 일: 구현, 테스트<br>
📦 내놓는 것: 구현과 실행 증거<br>
↪️ 넘길 때: 막히면 reviewer에게<br>
🚫 안 하는 일: 스펙 바꾸기, 스스로 승인<br>
🛡️ 장치: evidence-gate (경고)<br>
<img width="380" height="1" alt="">
</td>
</tr>
<tr>
<td valign="top">
<b>🔎 auditor</b><br>
<sub>Fable 5.2 | 왕복 밖 독립 점검</sub><br><br>
✅ 하는 일: 제출, 배포 전 최종점검<br>
📦 내놓는 것: 결정용 보고서<br>
↪️ 넘길 때: 고칠 사람만 권한다<br>
🚫 안 하는 일: 코드 수정, 결정<br>
🛡️ 장치: 설계와 다른 모델<br>
<img width="380" height="1" alt="">
</td>
<td valign="top">
<b>🙋‍♂️ helper</b><br>
<sub>Sonnet 5.6 | 보조</sub><br><br>
✅ 하는 일: 짧은 질문, 잡일 카드<br>
📦 내놓는 것: 짧은 답, 파일 정리<br>
↪️ 넘길 때: coder나 reviewer에게<br>
🚫 안 하는 일: 코드 작성, 설계<br>
🛡️ 장치: 적힌 경로만 커밋<br>
<img width="380" height="1" alt="">
</td>
</tr>
</table>

auditor의 봇 이름은 `fable-bot`이다. 승인도 점검 통과도 결정이 아니며, 결정은 사용자만 한다.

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
| 3. 리뷰 | reviewer | diff 확인, 검증 재실행, 결정용 요약 작성 | 🔴가 있을 때만 반려하고 최대 2회(대회는 3회). 넘으면 재설계 |
| 4. 최종점검 | auditor | 핵심 수치를 처음부터 다시 계산해 결정용 보고서 작성 | 되돌리기 어려운 결정 직전에만 한다 |
| 5. 결정 | 사용자 | 제출, 배포, 종료를 정해 지시 | 기준 미달로 진행하면 override로 기록한다 |

리뷰 지적은 🔴 필수(반려), 🟡 권장(승인 후 메모), 🟢 참고로 나눈다. 작은 요청은 카드 없이 처리한다. 리뷰만 필요하면 reviewer가 바로 보고, 일상 구현은 coder가, 짧은 질문은 helper가 맡는다.

## 개발과 일반

봇의 역할과 카드 흐름은 같고, 아래가 다르다.

| 구분 | 🛠️ 개발 | 💬 일반 |
|---|---|---|
| 맡기는 일 | 웹 기능, 버그, 화면 수정 | 대회 실험, 조사, 질문, 봇 운영 |
| 시키는 곳 | Discord #coding | Discord #일반 |
| 작은 수정 | Paseo 앱에서 diff와 화면을 보며 직접 | 카드 없이 대화로 |
| 자동으로 붙는 스킬 | 코드 리뷰, 테스트 설계 | 없음 (질문에 맞춰 고른다) |
| 반려 상한 | 2회 | 대회 카드는 3회 |
| 실험 기록 | 없음 (git 커밋) | 대회는 MLflow에도 남긴다 |
| 사용자가 정하는 것 | 배포 | 제출 |

## 알림

| 어디 | 무엇 |
|---|---|
| 카드를 시킨 Discord 대화 | 카드 완료, 막힘, 리뷰 결과 |
| #알림 채널 | cron 감시와 비용 보고, 주간 진단 (주간 진단 2개만 토큰을 쓴다) |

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
| [`docs/14_스킬.md`](docs/14_스킬.md) | 스킬 목록, 고르는 방식, 관리 규칙 |

## License

MIT
