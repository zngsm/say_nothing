# Codex 작업 지침 — DON'T SAY IT! v2.0

## 시작 전
이 문서는 프로젝트 루트에 배치. ZIP은 AGENTS.md 및 CODEX_PROMPTS.md를 루트에, 나머지 명세도 루트에 배치한다. 기존 프로젝트에 AGENTS.md가 있다면 덮어쓰지 말고 기존 지침과 병합한다. docs/로 이동한 경우 실제 경로를 확인해 읽는다.
1. PRD.md → GAME_RULES.md → ARCHITECTURE.md → API_SPEC.md → DISCORD_STT.md → UI_SPEC.md → TEST_PLAN.md → IMPLEMENTATION_PLAN.md → LOCAL_HOSTING.md 순으로 읽기.
2. 기존 코드/AGENTS.md/설치 환경 확인. 기존 작업 손상 금지.
3. 최신 v2.0 우선: 구버전 난이도/배정 모드/웹 마이크/특수 미션 설정 폐기. 사용자 확정 사항 > v2.0 규칙 > 구현 제안. 충돌 발견 시 명시하고 동작 변경 전 질문.
4. Phase 0부터 작은 단위로 구현. 실제 Discord 토큰/테스트 채널 미제공 시 요청하거나 mock만 진행. PoC 미검증을 성공 처리하지 말 것.

## 변경 불가 핵심
- Discord 전용, OAuth2, Hybrid STT, 효과음(TTS 금지), 3~10명.
- 방장 설정 세 개만: mode, total_rounds, round_seconds.
- 매 라운드 랜덤 원형 순서로 다음 참가자 단어 직접 지정 또는 추천. 방장 질문 매 라운드 입력/추천/자동 보충.
- survival: 적발 시 탈락 및 실제 서버 음소거; 생존자 점수; 라운드 종료/재개/장애 복구.
- score: 적발 시 감점·즉시 시스템 교체; 계속 대화, 서버 음소거 금지.
- 두 모드 추리: 정답 시 교체, score 정답 보상; 힌트 없음.
- 자신의 활성 단어는 서버 직렬화 전에 제외(방장 포함). 음성 전체/원본 파일 저장 금지, 동의한 사용자만 인식.
- 아직 검증 전인 밸런스 기본값은 GAME_RULES 표대로. 별도 방장 옵션 추가 금지.

## 구현 기준
- Python/FastAPI 모듈러 모놀리스, React/TS/Vite, 독립 STT worker. 실제 라이브러리 버전은 PoC 후 고정.
- 도메인은 FastAPI/Discord/클라우드에 의존하지 않는다. 상태는 Room Actor 한 곳에서 직렬 변경, I/O는 adapter/side-effect executor. Strategy로 모드 분리. Clock/RNG/Provider DI.
- REST/WS schema에 필드 추가/변경 시 API_SPEC과 contract tests 함께 갱신. Snowflake 문자열, 이벤트 순서/idempotency, room/round/version 검증.
- 자기 단어/추천 데이터 추론 유출, OAuth authorization, consent 및 mute recovery를 우선 테스트.
- persistent mute ledger는 API 호출 전에 기록, 실패/재시작 조정 및 외부 moderator 변경 불명확 시 수동 확인. 전체 서버 일괄 unmute 금지.
- secret/token/음성/전체 transcript를 로그/fixtures/git에 넣지 않는다. 클라우드 전송은 별도 동의.
- 단일 프로세스 인메모리 설계 유지, 불필요한 Redis/Kafka/K8s/DB 추가 금지.

## 실행 환경 및 작업 경계
- 사용자 요청은 필요한 때만 켜는 로컬 호스팅. LOCAL_HOSTING.md 준수. Tailscale Funnel은 공개 URL이며 Discord 로그인/방 membership 검증은 필수.
- Codex 실행 환경이 실제 Windows/GPU와 다른 경우 차이를 명시하고 mock 검증만 수행. 원격 장비/실계정 접근 가능하다고 추정하지 않는다.
- 작업 시작 시 git status 및 해당 경로의 지침 확인; 기존 사용자 변경 절대 덮어쓰지 않음. 작업 가능한 범위에서 계획 후 실제 파일 수정, 테스트, diff 확인.
- 단계별 진행 기록을 docs/PROGRESS.md에 작성 및 갱신: 작업 ID, 상태 PASS/FAIL/NOT_RUN/BLOCKED, 변경 파일, 실행 명령, 결과, 다음 단계. 다른 세션도 이를 읽고 재개.
- 설치, 네트워크, 계정 인증, 실서비스 공개 등 필요한 권한이 없으면 구체적으로 요청. 비밀값을 프롬프트에 요청하지 않고 로컬 .env에 직접 입력하게 안내.
- 현재 사용자 환경에서 지원하는 경우에만 병렬 작업 고려; 공통 계약 먼저 확정하고 동일 파일/스키마 동시 수정 금지. 서브에이전트 기능을 가정하지 않는다.
- 의사결정이 규칙 변경/비용/보안에 영향을 주지 않으면 작은 합리적 가정으로 진행하고 기록.

## 작업 보고 계약
각 작업에서:
- 작업 ID 및 관련 요구사항/테스트 ID 명시.
- 구현 범위/변경 파일/설계 결정 기록.
- 관련 테스트 실행 및 실제 결과 보고(미실행이면 이유).
- 실패/막힘/검증 전 항목과 다음 작업을 분리.
- 테스트 없이 전체 리라이트 금지. 작은 diff, 기존 테스트 보존. 배포/실 결제/외부 계정 변경은 사용자 승인.
- 제안한 명령이 실제 scaffold에 있는지 확인 후 실행.
- 코드 주석은 이유와 제약 위주; 외부 API는 실제 문서/설치 버전 확인.

## Codex 작업 단위 예시
전체 시작/재개/단계별 프롬프트는 CODEX_PROMPTS.md 사용. 아래는 간단한 작업 예시.
- "P0-1~P0-2 수행. 공식 DAVE 사양 및 현재 라이브러리를 확인해 동의한 두 명의 음성을 분리 수신하는 PoC 작성. 실제 테스트 없으면 NOT_RUN."
- "P2-1~P2-3 구현. FakeClock/seeded RNG/Mock STT로 T02~T18 테스트. Discord adapter 의존 금지."
- "P3-3 구현. SQLite ledger crash tests, 기존 mute 보존, score mode mute 호출 0. 권한 없는 테스트는 mock과 실제 상태 구분."
- "P4-1~P4-3 구현. 서버 phase와 projection 기반 화면, 원형 10명/모바일 대응, 방장 설정 최소화. Playwright mock E2E 실행."

## 첫 작업
현재 git 상태 및 환경 확인 → 문서 읽기 → Phase 0 계획/필요 자격증명 정리 → 실제 Discord PoC 또는 검증 차단 사유 기록. 미검증 상태에서 production 배포 금지.
