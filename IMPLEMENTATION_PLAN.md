# 개발 실행 계획 v2.0

## 운영 원칙
Phase 0 선행. 기술 검증이 막히면 실제 연동을 성공했다고 표시하지 말고 독립 도메인/Mock 개발만 진행한다. Codex에 단계별 작업을 전달하고 실제 Discord 계정/토큰/권한, 외부 전송, 배포는 운영자가 승인/설정. 이전 기획서의 구버전 설정/배정 모드를 복원하지 않는다.

## Phase 0 — 기술 검증 (필수 게이트)
| 작업 | 산출물 | 완료 기준 |
|---|---|---|
| P0-1 Discord voice PoC | poc/voice_receiver, docs/poc-report.md | DAVE 협상, 사용자별 디코딩, 2명 동시 발화 |
| P0-2 수신/효과음 공존 | sound fixture, receive metrics | 사용자 음성 수신 지속, 봇 제외, 재키잉/재연결 |
| P0-3 STT 벤치 | worker prototype, aggregate report | 한국어 검출/오적발/지연 및 3/6/10인 부하 측정 |
| P0-4 음소거/복구 | isolated test guild, crash test | 권한 확인, 기존 mute 보존, 복구 및 모호 상태 안내 |
| P0-5 Provider 선정 | decision record/locked deps | Local 모델, cloud 후보 및 보관/동의, DAVE deps 고정 |
의존: 운영자가 테스트 Guild/bot/token/OAuth redirect, 테스트 참가자, GPU 환경, 필요시 cloud 키 제공. 원본 음성 및 token을 결과물에 넣지 않음. 결과는 PASS/FAIL/NOT_RUN, 실제 버전, 명령, 기대/관측, 이슈와 대안 명시.

## Phase 1 — 기반
- P1-1 repo scaffold(backend/frontend/stt-worker), pyproject + lockfile, package lock, .env.example, lint/test, CI.
- P1-2 OAuth2/session/CSRF, Discord slash commands, guild/channel validation, roster/consent.
- P1-3 Room Actor, REST/WS typed contract, per-viewer snapshot, reconnection, single room per guild.
- P1-4 대기실 및 3가지 방장 설정. mock adapter로 3 browser contexts.
완료: API_SPEC의 인증/phase/권한/sequence 테스트 및 T01/T19~22/T29.

## Phase 2 — 게임 엔진
- P2-1 pure domain, injected clock/RNG, Ruleset, phase/time transitions.
- P2-2 round preparation: shuffle/assignment, words/questions catalog, 추천/직접 입력/timeout 자동 보충.
- P2-3 Mode Strategy: survival/score, 추리/쿨타임/교체 버전, scoring/settlement/appeal/participation.
- P2-4 UI projection security, 결과 집계 및 시상식, rematch.
완료: T02~18, T20~21, T32 도메인 및 API 테스트. Discord 없이 가상 clock과 fake inputs로 양 모드 완주.

## Phase 3 — 실제 음성 및 복구
- P3-1 검증된 VoiceReceiver adapter, consent filters, VAD/resample/bounded queue.
- P3-2 Local/Cloud/Auto providers, timeout/circuit breaker/health, transcript matcher, version/utterance dedupe.
- P3-3 Discord SoundQueue 및 mute executor; SQLite write-before-effect ledger, startup reconciliation, retry/safe manual recovery.
- P3-4 API 오적발 처리, 실제 권한/채널 이탈/재접속 연동, 로그 최소화.
완료: T23~30 및 P0 기준 재확인. 점수 모드 mute 호출 0, 서바이벌 복구 실패 시 진행 차단.

## Phase 4 — UI 통합/배포 준비
- P4-1 준비 화면(원형, 금칙어 입력 및 추천, 방장 질문 및 추천).
- P4-2 플레이 화면(질문/타이머/상대 단어/자기 ???/추리/로그/연결) + 두 모드 시각화.
- P4-3 라운드/최종 결과, 재경기, 모바일/접근성, 오류 UX.
- P4-4 Windows 로컬 실행/종료 스크립트, Docker Compose 또는 검증된 native 구성, Tailscale Funnel, persistent ledger volume, secret 관리, private STT route, readiness/health. LOCAL_HOSTING.md 준수.
- P4-5 실제 3/6/10인 양 모드 테스트, 30분 지속, 장애/복구 및 품질 리포트, 운영 runbook.
완료: TEST_PLAN.md 릴리스 게이트. 로컬 검증 후 사용자 승인으로 Funnel 공개 및 실제 플레이 테스트. 상시 유료 인프라는 필수 아님.

## 실행 명령 계약 (scaffold에서 구현할 목표)
    cd backend && uv sync && uv run pytest
    cd frontend && npm ci && npm run lint && npm run typecheck && npm run test && npm run build
    cd frontend && npm run test:e2e
    docker compose config
    docker compose up --build
실제 lockfile과 script가 생성되기 전에는 실행 가능하다고 주장하지 말 것. Local worker의 별도 compose profile 또는 사설 remote endpoint 지원. Dev mock은 ENABLE_MOCK=true와 APP_ENV=development에서만 허용.

## 사용자 준비 / 에이전트 담당
| 운영자 | 코딩 에이전트 |
|---|---|
| Discord 앱 생성/설치, OAuth redirect, token/secret 제공 | OAuth/봇/검증 스크립트/문서 |
| 테스트 음성 채널 및 참가 동의 | 음성 pipeline/fakes/실제 PoC support |
| STT 서버 장비 및 API 선택/키 | provider adapters/benchmark/설정 |
| Tailscale 계정 인증, Funnel 활성화 승인 및 OAuth Redirect URL 등록 | compose/CI/runbook/health |
| 플레이 테스트 및 밸런스 확정 | 기능 구현/테스트/버그 수정 |
코딩 에이전트는 새로운 UX 결정이나 밸런스 정책이 필요하면 proposal로 기록하고, 핵심 확정 룰은 사용자 승인 없이 변경하지 않는다.

## 초기 작업량
추정만: Phase 0 6~12h, Phase 1 6~10h, Phase 2 10~16h, Phase 3 8~14h, Phase 4 12~20h. 전체 42~72h(보수적 총 작업량), Discord 라이브러리/환경 장애에 따라 추가. 완료 일정 보장 아님.

로컬 호스팅 간소화 및 AI 개발이 원활할 때 19~35시간은 낙관적 추정치이며 실제 완료 시간을 보장하지 않는다. 먼저 PoC 결과로 재산정한다.
