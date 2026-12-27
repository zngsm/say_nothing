# Codex 실행 프롬프트 — DON'T SAY IT! v2.0

## 사용법
ZIP을 프로젝트 폴더에 해제. AGENTS.md를 프로젝트 루트에 둔다. 기존 저장소 파일과 충돌하면 덮어쓰지 말고 지침을 병합한다. Codex에서 해당 프로젝트를 열고 아래 첫 프롬프트를 그대로 입력한다. 이 패키지는 실제 코드가 아닌 개발 명세이며, 인증값과 외부 환경은 별도로 준비한다.

## 1. 최초 실행 (권장)
```text
현재 프로젝트의 DON'T SAY IT! v2.0을 실제 구현해줘.

루트 AGENTS.md 및 모든 명세(PRD, GAME_RULES, UI_SPEC, ARCHITECTURE, API_SPEC, DISCORD_STT, TEST_PLAN, IMPLEMENTATION_PLAN, LOCAL_HOSTING)를 먼저 읽고 구버전 규칙은 무시해. git 상태와 실행 환경을 확인하고 기존 사용자 변경은 보존해.

IMPLEMENTATION_PLAN의 Phase 0부터 시작해. 기존 코드가 없다면 필요한 최소 scaffold, PoC, 테스트를 구현하고 실제 실행해. 특히 DAVE 환경에서 Discord 봇의 사용자별 음성 수신/송수신, 한국어 STT, 음소거 복구 가능성을 먼저 검증해.

목표는 지인 3~10명이 게임할 때만 기존 Windows PC에서 서버를 켜고 Tailscale Funnel 무료 HTTPS 주소로 접속하는 웹 게임이야. 도메인 구매, 유료 서버 상시 운영, Vercel 배포는 필수가 아니야. Discord OAuth2, Hybrid STT, 두 모드, 매 라운드 원형 랜덤 배치 및 지정/추천, 방장 질문, 양쪽 모드 추리, 효과음 등 확정 요구사항을 유지해.

계획 설명만 하고 끝내지 말고 현재 환경에서 가능한 구현과 테스트를 진행해. 해결 가능한 오류는 수정하고 테스트를 다시 실행해. 실제 Discord 토큰/동의한 테스트 참여자/GPU가 필요하거나 환경이 지원하지 않으면 구체적인 사용자 준비 항목만 요청하고, 독립 도메인/Mock 개발은 계속해. API 키나 토큰을 채팅/로그에 출력하지 말고 .env.example과 로컬 입력 방법을 제공해.

각 단계의 작업 ID, 변경 파일, 실제 실행 명령 및 결과, 미검증/차단 이슈, 다음 단계를 docs/PROGRESS.md에 저장해. 모의 테스트와 실제 연동 검증을 분리해 PASS/FAIL/NOT_RUN/BLOCKED로 표시하고, Phase 0 미검증 상태에서 실제 공개 배포는 하지 마. 사용자 승인 없이 유료 리소스 생성, 계정 변경, 외부 음성 전송, 공개 서버 운영을 하지 마.

검증된 작업은 이어서 진행하고, 완료 조건은 TEST_PLAN을 기준으로 판단해.
```

## 2. 다음 세션에서 재개
```text
AGENTS.md 및 docs/PROGRESS.md, 현재 git 상태, 관련 명세를 읽어. 이미 구현된 작업은 불필요하게 반복하지 말고 마지막 BLOCKED/NOT_RUN 항목의 전제 조건을 확인한 후 진행 가능한 다음 작업을 실제 구현·테스트해. 실패 테스트는 원인 분석 후 수정하고 기록해. 변경 파일, 명령, 실제 결과 및 사용자에게 필요한 조치만 보고해.
```

## 3. Phase별 독립 작업 프롬프트
- P0: Discord DAVE 사용자별 수신 및 효과음 송신 PoC, STT 성능과 mute 복구 실험. 실제 테스트가 불가능하면 NOT_RUN. 검증된 의존성 버전과 방법 기록.
- P1: OAuth/session/CSRF, bot command, room actor, REST/WS, viewer-specific snapshot. mock adapter와 3 browser contexts 기반 테스트 수행.
- P2: 순수 게임 엔진과 랜덤 원형 배치, 질문/금칙어 추천, survival/score, 추리, 버전, 정산/이의제기. FakeClock/RNG로 테스트.
- P3: 실제 voice adapter 및 Hybrid STT, consent, matcher, effects, SQLite mute ledger. 재시작/권한실패/동의 철회 검증.
- P4: 웹 화면/모바일, 전체 E2E, start/stop 실행 자동화, Funnel 및 OAuth 설정, 로컬 운영 runbook. 미검증 실배포 금지.

## 4. 출시 전 검증
```text
TEST_PLAN과 LOCAL_HOSTING의 완료 조건을 기준으로 현재 구현을 감사해. 요구사항 R01~R15 및 테스트 T01~T32를 실제 증거와 매핑해 PASS/FAIL/NOT_RUN/BLOCKED를 기록해. 자기 금칙어 누출, 음소거 미복구, 동의 없는 음성 전송, 재접속, 라운드 타임아웃을 우선 점검하고 수정 후 재검증해. 실제 음성 및 GPU/Funnel 검증을 하지 않았다면 완료로 표시하지 마. 사용자가 바로 실행할 로컬 runbook과 남은 수동 검증 목록을 만들어.
```
