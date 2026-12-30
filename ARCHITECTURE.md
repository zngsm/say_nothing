# 시스템 설계 v2.0

## 구성
모듈러 모놀리스(FastAPI + Discord bot, 단일 프로세스) + 독립 STT worker. 웹 React/TS/Vite + Tailwind, REST TanStack Query, WS Zustand. Python 3.12 후보, Pydantic v2, pytest; 실제 음성 라이브러리 호환 버전은 Phase 0 고정. Redis/Kafka/Postgres/K8s 불필요. SQLite는 음소거 복구 ledger 전용. 단일 uvicorn worker, 자동 reload는 개발 전용.

    Discord voice/commands ──> Discord adapter ──> Audio pipeline
                 ^                                    |
                 | effects/mute                        v
                 |                            STT router ── Local worker
                 |                                    | └── Cloud API
                 |                              Transcript
                 |                                    v
    React <── HTTPS/WSS ── FastAPI ──> Room Actor <── Matcher
                                         |
                                    GameEngine
                                         |
                                  Events / Projections
                                         |
                                Discord effects executor
                                         |
                                  SQLite mute ledger

## 코드 구성 목표
    frontend/src/{api,features,components,stores,websocket}
      features/{auth,lobby,settings,preparation,game,result}
    backend/app/
      main.py, config.py
      api/{auth,rooms,websocket}.py
      domain/{room,player,round,word,event}.py
      application/{room_actor,commands,game_engine,projection}.py
      game/{assignment_manager,question_manager,guess_manager,modes}
      discord_bot/{client,commands,voice_receiver,mute_manager,sound_player}.py
      audio/{buffer,resampler,vad}.py
      stt/{provider,local,cloud,router}.py
      matching/{normalizer,matcher}.py
      infrastructure/{room_repository,session_repository,mute_ledger}.py
      resources/{words.json,questions.json,sounds/}
    backend/tests/
    stt-worker/{app,tests,Dockerfile}
    docker-compose.yml, docker-compose.local.yml, Caddyfile, .env.example
    docs/ (specifications; AGENTS.md at repo root), start.bat, stop.bat

## 도메인 및 불변식
| 모델 | 필드/책임 |
|---|---|
| Room | room_id, guild_id, voice_channel_id, host_id, phase, settings, player_ids, sequence |
| Player | discord_id(str), display_name/avatar, connected, consent_local/cloud, ready, score, alive, mute_status |
| Game | game_id, roster, round_index, ruleset version, result |
| Round | round_id, ordinal, order_ids, assignment map, question, prep_deadline, countdown_deadline, play_deadline, paused_remaining, stats |
| Assignment | assignment_id, owner_id(target), author_id(nullable SYSTEM), word, version, effective_from/to, protected_until, reveal_status |
| SpeechChunk | utterance_id, room/round/voice_epoch, player_id, word_version, start/end, pcm |
| Violation | violation_id, word_version, player, occurred_at, state ACTIVE/REVERSED, score_delta |
| GuessAttempt | command_id, player, word_version, correct, timestamp; 원문은 장기저장 금지 |
| ScoreEvent | event_id, reason, delta, player, round, reversal_of(nullable) |
| MuteOperation | operation_id, guild/player/channel/game ID, prior_mute, operation status, timestamps |
Question 및 WordSuggestion은 static pool; 사용 이력은 해당 라운드/게임에서만 보관.
- 게임 상태를 직접 수정하는 주체는 Room Actor 1개뿐. GameEngine은 외부 I/O 없는 순수 로직.
- Strategy: Survival/Score 각각 on_violation, on_guess_success, settle_round, should_end; 공통 추리권/단어 버전/질문/타이머는 shared.
- 서버 단조시계 및 wall clock 분리(서버 전송용 epoch ms). Clock/RNG 주입으로 테스트.
- 각 방의 bounded queue(초기 256 commands), 음성 큐 별도 상한. 상태 변경 도중 네트워크 I/O 금지. Discord 호출은 side-effect executor가 실행 후 성공/실패 command를 actor에 반환.
- command_id 중복 방지 per session/player/game; 내부 STT utterance_id 및 version idempotency. 점수는 이벤트 원장으로 추적; reverse는 원본 1회만.
- timed events는 game_id/round_id/phase_epoch와 함께 제출. 오래된 타이머 무시. pause는 진행시간 freeze; resume 새 deadline 및 voice epoch. pause 이전 확정 결과만 반영하며 미처리 버퍼는 폐기/메트릭.
- actor가 사용자별 projection을 생성하여 WS 발행 순서 보장. 연결별 bounded queue; 느린 소비자 disconnect/resync. 자기 단어는 직렬화 전에 제거, 공개 이력만 제외 대상 아님.
- Room repository 메모리. Guild당 1게임을 atomic reservation. 재경기 시 game_id 교체. 결과 최대 24시간 또는 서버 재시작까지; 방 TTL/세션 TTL(초기 24h) 운영 정책.
- 외부 STT worker에는 내부 인증, 최소 metadata, PCM 일시 전달. 단어/질문/Discord 프로필 불필요; opaque IDs 사용.
- 봇 연결, STT queue 지연, provider 오류, mute 실패는 health command로 알리고 자동 PAUSED. 침묵을 STT 장애로 오인하지 않도록 health와 유효 발화 별도.

## 인프라 (로컬 우선)
| 컴포넌트 | 실행 |
|---|---|
| Web | React 정적 빌드, FastAPI 또는 로컬 reverse proxy에서 같은 origin으로 서비스 |
| App | FastAPI + bot lifecycle, single worker |
| Local STT | faster-whisper, 독립 worker, Windows/WSL2 CUDA 후보 |
| Cloud STT | 운영자 선택 provider, 키는 backend secret, 외부 전송 별도 동의 |
| SQLite | persistent volume, mute ledger migration |
| 공개 접속 | Tailscale Funnel 무료 HTTPS hostname 후보, WebSocket 포함 검증 필요 |
기존 i5 13세대/RTX 3060 Ti/RAM 32GB Windows PC를 우선 운영 호스트로 제안한다. Mac은 개발, iPad/Galaxy는 테스트. 클라우드 VPS, 별도 도메인, Vercel은 선택 사항. 동일 origin 유지, 게임 HTTP 포트만 공개, STT worker/SQLite/관리 포트 비공개. Docker Compose 또는 호환성 검증된 native 방식으로 일괄 start/stop. 상세는 LOCAL_HOSTING.md.
실제 Discord 토큰/Client Secret 필요; Cloud API 키는 사용 시만. Mock은 로컬 개발 전용.
환경변수 예: APP_ENV, PUBLIC_BASE_URL, DISCORD_BOT_TOKEN, DISCORD_CLIENT_ID, DISCORD_CLIENT_SECRET, DISCORD_REDIRECT_URI, SESSION_SECRET, STT_MODE, STT_LOCAL_URL, STT_WORKER_TOKEN, STT_CLOUD_PROVIDER, STT_CLOUD_API_KEY, MUTE_DB_PATH, ENABLE_MOCK.
비밀은 .env.example에 값 없이 명시, 로그/브라우저 번들/리포지토리 금지. HTTPS/WSS, origin allowlist, CSRF, 입력 크기 제한 및 rate limit.

## 관측성
구조 로그는 room/game/round opaque ID, event ID, 경고/error code, 큐 길이, STT latency, mute restore status만. 원본 음성/전체 transcript/secret word/토큰 로깅 금지. metrics: queue depth, dropped chunks, latency histogram, provider failures, mute outstanding, active rooms, websocket reconnect. 단어 검출 품질은 동의한 테스트 데이터로 별도 평가.


## HUB19 2026-12-30 발음 게임
발음 게임은 기존 Discord DAVE 로컬 음성 경로와 단일 음성 게임 제한을 사용한다. 현재 차례에만 해당 좌석에 0이 아닌 턴 번호를 전송한다. 이전 턴과 다른 사람의 결과는 무시한다. 인식 결과를 NFC로 정규화하고 공백·구두점을 제거한 뒤 카드별 허용 표기(예 원리/월리, 논리/놀리, 신라/실라) 중 일치하는 경로의 진행 위치만 유지한다. 카드 간 짧게 끊어 읽는 것을 권장한다. 개인화 관찰 제외. STT가 교정한 발음과 실제 음소를 구별할 수 없는 한계가 있다.


## CLOUD01 · 채널별 게임방과 선택형 원격 STT (2026-12-30)
단일 프로세스에서 (guild_id, channel_id)별 Actor 및 인증 범위를 분리하고 음성 슬롯과 클라우드 시간 한도를 공유한다. 기존 Node DAVE 수신기와 모더레이션 원장은 호스트에서 실행한다. STT_MODE=MODAL인 경우에만 별도 Remote 어댑터가 전원 동의를 검사해 인증된 HTTP 경로로 음성 구간을 전달한다. 시간 추정치는 SQLite에 UTC 날짜와 초 단위로만 기록한다. Linux Compose는 Uvicorn 한 프로세스, 루프백 포트, 읽기 전용 앱과 설정, 영속 상태 볼륨을 사용한다. 운영 절차는 docs/CLOUD_HOSTING.md에 있다.
