# DON'T SAY IT! v2.0 개발 기록
2026-12-24 Windows. 루트 11개 명세 확인. git status --short 실행 불가(Git 및 .git 없음). nvidia-smi RTX 3060 Ti 확인. Python 3.12.10 프로젝트 전용 설치.
P0-1~5 BLOCKED 실계정 및 테스트 참가자 없음. 수신 필터 → 매칭 → 복구 모의실험 후 독립 개발 진행.
P0-1~4 모의 부분 PASS T23~28 T30. poc/voice_receiver.py, backend/ledger.py, backend/test_poc.py 및 .env.example, .gitignore, docs/poc-report.md 추가. .runtime/python.exe -m pytest -q 8 passed. 합성 바이트 및 단어 단위 매칭, API 직후 중단과 재개 확인. 실음성·DAVE·실제 권한·모델 NOT_RUN.
P1-1~3 backend/requirements.lock, frontend/package*.json, backend/actor.py. 모의 인증 및 방 직렬 처리 개발 중. OAuth 및 slash BLOCKED.
P2-1~4 R02~08 R11~12 R14 부분 PASS backend/game.py, backend/test_game.py. .runtime/python.exe -m pytest -q 16 passed. T01~18,20,21,29,32 중 인원, 셔플, 비밀, 정산, 지연 판정, 이의, 재경기 등 부분 검증. P3 실연동 BLOCKED. P4 DEMO에만 연결.

## 2026-12-24 후속 검증
실제 릴리스 게이트는 BLOCKED. 아래 PASS는 기재된 범위에서만 유효하다. Git 실행 파일 및 저장소가 없어 git diff 불가. 새 파일 목록과 코드, API_SPEC.md 후속 항목을 직접 확인했다.

|작업 / 요구사항|상태와 근거|변경 파일 / 다음 단계|
|---|---|---|
|P0-1~2, P3-1 R09 R13 R15|모의 PASS T25 T26 T30. 48 kHz stereo 20ms 가정, 합성 3/6/10 스트림 분리, 철회 및 버전별 폐기. 효과음 생성만 검증|poc/audio.py, sound.py, voice_receiver.py, backend/test_audio.py. DAVE, 실제 포맷, 동시 송수신, 재연결 NOT_RUN|
|P0-3,5 P3-2 R09~10|모의 PASS T23~24. 조사 예제, AUTO 동의 확인 및 통계 수식|stt-worker/benchmark.py, backend/test_poc.py. 실제 STT worker, 형태소 분석, GPU 성능 및 모델 선정 NOT_RUN|
|P0-4 P3-3~4 R06 R14|모의 PASS T07~09 T18 T27~28. 제한된 대상 복구, 적용 및 복구 중단 후 SQLite 재조회, 권한 실패 시 정지|backend/ledger.py, poc/executor.py, backend/test_integration.py. 실제 Discord REST와 소유권 확인 BLOCKED|
|P1-1~4 R01~02 R11|DEMO PASS T01 T19~22 T29 일부. 동일 origin, 인증 없는 WS 차단, 모의 좌석 재접속, 적발 주입 거절. 단일 방 3석 고정|backend/main.py, actor.py, test_contract.py, API_SPEC.md, .github/workflows/mock.yml. CI 원격 실행, 실 OAuth와 CSRF, 채널 검증, 이벤트 배치 NOT_RUN|
|P2-1~4 R03~08 R11~12 R14|도메인 PASS T02~18,20~21,32 일부. 가상 시계 양 모드 3/6/10명 10라운드. 정산 시 mute 확인 전 진행 차단|backend/game.py, test_game.py, test_boundaries.py. 닉네임 검증, 이탈 처리, 칭호와 전체 이벤트 원장 미완|
|P4-1~3 R02~08 R11~12|DEMO PASS 3개 Edge context 강제 종료/재경기. T31 360/768/1440 가로 넘침 검사. 10명 UI, 원형 표시, 이의 UI, 자동 재접속 미완|frontend/index.html, src.tsx, style.css, tsconfig.json, package*.json, demo.spec.cjs, playwright.config.cjs|
|P4-4~5 R01 R14|로컬 전용 start-demo.bat, docs/RUNBOOK.md. T33~36 운영 자동화, HTTPS/WSS, 30분 실증 NOT_RUN|Tailscale 미실행. 운영 인증 및 PoC 후 사용자 승인 필요|

검증 명령은 docs/RUNBOOK.md 참고. .runtime/python.exe -m pytest -q 40 passed, Starlette TestClient의 httpx 지원 중단 예정 경고 1건. Ruff 검사 PASS. TypeScript 초기 CSS 선언 오류 FAIL → vite/client 추가 후 npm.cmd run typecheck PASS. npm.cmd run lint(Prettier), npm.cmd run build PASS. npm.cmd run test:e2e 기본 1 passed. 실제 음성이나 토큰을 사용하지 않았다.
P4-1~3 최종 확인 PASS. frontend에서 $env:FULL_ROUND="1" 설정 후 npm.cmd run test:e2e 1 passed (2.8분). Edge 3세션, 양 모드 각 1분 라운드, 수동 재접속, 정답 교체, 자연 종료 및 재경기. 기본 강제 종료 시나리오 재실행 1 passed (13.2초). pytest 40 passed 및 Ruff 재확인. 다음 P0-1은 격리된 Discord 테스트 채널과 동의한 2명 및 로컬 .env 준비 후 실제 adapter 작성·검증.

P0-1/P0-4 R01 R09 R14 T26~28 사전 점검. poc/preflight.py 추가. .runtime/python.exe poc/preflight.py 실제 Discord GET 봇 인증, 앱 ID 일치, 서버/음성 채널 일치, View/Send/Connect/Speak/Mute 권한 비트 PASS. OAuth secret 교환, 역할 계층, 실제 음성 수신 및 음소거 NOT_RUN. pip index versions discord-ext-voice-recv-dave --pre 결과 일치 배포판 없음. 다음은 동의한 두 화자 확인 후 DAVE 수신 후보 검증. 공개 및 음성 처리 없음.
P0-1 R09 R15 T26 부분 실증. poc/receive.cjs, poc/package*.json. poc에서 node receive.cjs (Node 22.16.0, @discordjs/voice 0.19.2, davey 0.1.12, opusscript 0.0.8). 동의한 두 명 채널. 첫 연결 DAVE 1 이후 stream error FAIL. 2초 대기 후 재시도 DAVE 1 및 30초 PCM 분리 PASS. peak 400 이상 각 196/897패킷, 두 번째 화자 패킷 중 첫 화자 수신 후 50ms 이내 29건. 실제 발화 내용과 화자 정답 대조, 재현성, 재키잉, 효과음, STT, mute NOT_RUN. 다음 P0-2. 실행 전 두 사람 동의 재확인 필요.
P0-3 R09 R15 T23 T36 부분 실증. poc/live_stt.py, poc/receive.cjs, stt-worker/requirements-poc.lock. .runtime/python.exe poc/live_stt.py 실제 2인 동의 세션 45초 DAVE 1, faster-whisper 1.2.1 Systran small CPU int8, 파이프 처리. 수신→로컬 인식 PASS. 24청크, 치킨/게임 각각 A 4/0 B 1/4. B 추가 1건 원인 미확인. 마지막 임계치 초과 프레임부터 매칭까지 전체 청크 중앙값 2620.5ms. 정확도와 p95 목표 판정 불가. 원음 및 전체 문장 저장 없음. pytest 40 PASS. 다음 GPU 지연 최적화, P0-2 효과음 공존 및 P0-4 실증 NOT_RUN.
P0-3 T36 poc/live_stt.py 및 stt-worker/requirements-poc.lock 변경. 첫 CUDA 추론 FAIL cublas64_12.dll 누락. .runtime/python.exe -m pip install nvidia-cublas-cu12 후 .runtime/python.exe poc/live_stt.py --bench --gpu 및 --bench PASS. RTX 3060 Ti fp16 75/82ms, CPU int8 1059/1097ms (2초 무음 10회 워밍업 후 중앙값/p95). 실제 대화와 게임 동시 부하 NOT_RUN. 동의한 2명 확인 후 --gpu 실행 예정.
P1-2 R01 T22 backend/oauth.py 및 backend/test_oauth.py 추가. Discord OAuth code 교환, state 일회성/5분 만료, 채널 확인, 세션 및 로그아웃 CSRF 모의 PASS. .runtime/python.exe -m pytest -q 42 passed. 실제 callback 및 WS 방 권한 연동 NOT_RUN. P4-4 T34 공개 사용자 승인 수신. winget install --id Tailscale.Tailscale -e --source winget --silent --disable-interactivity --accept-source-agreements 실행, 설치 관리자 해시 확인 후 Windows UAC 대기 BLOCKED. 승인/로그인 후 hostname 확인, redirect 등록, 실제 인증과 게임 연동 및 릴리스 게이트 검증 필요. 데모 공개 금지. Funnel 미실행.
P4-4 T34 T35 설치 성공. Tailscale status --json Running, funnel status No serve config. .env 빈 PUBLIC_BASE_URL, DISCORD_REDIRECT_URI, SESSION_SECRET 설정. P1-2 FastAPI TestClient 실제 로컬 설정으로 /auth/discord/login 303 및 redirect_uri 일치 PASS. .runtime/python.exe -m pytest -q 42 passed. Discord Portal Redirect 등록 필요. 실제 로그인 및 HTTPS/WSS NOT_RUN. 미공개.
P4-4 T34 T35 로그인 점검 전용 backend/login_probe.py, frontend/login.html, backend/test_oauth.py. .runtime/python.exe -m pytest -q 43 passed. uvicorn backend.login_probe:build --factory --host 127.0.0.1 --port 8766 --no-proxy-headers --no-access-log --log-level critical 실행. 정상 Host에서 / 200, 비인증 /api/me 401, 데모 및 .env, docs 404 확인. tailscale funnel --https=443 http://127.0.0.1:8766 실행, 계정 Funnel 활성화 대기 BLOCKED. 다음 funnel status 및 실제 외부 HTTPS, OAuth 확인. 게임과 음성 미공개.
P4-4 T34 후속 Funnel 활성화 성공. foreground 로그인 전용 프록시 실행 중. HTTPS / 첫 10초 timeout 후 재시도 200 PASS (동일 PC). 외부망 및 Discord 실제 로그인 NOT_RUN. 테스트 종료 시 해당 foreground 프로세스만 종료.
P1-2 T22 T34 실제 채널 입장 후 OAuth 로그인 성공 사용자 확인. backend/oauth.py, backend/test_oauth.py 채널 오류와 쿠키 만료 구분, 재시도 및 지정 채널 링크 추가. pytest 43 passed. 로그인 서버 재시작으로 기존 메모리 세션 초기화. WSS 및 게임 통합 NOT_RUN.

P1-3~4 P2-4 P4-1~3 R01~08 R11~12 웹 테스트. backend/playtest.py, actor.py, game.py, oauth.py, test_playtest.py, frontend/src.tsx, style.css, ten.spec.cjs 및 API_SPEC.md. 음성 처리 없는 단일 채널 테스트로 한정. 첫 입장자가 방장. 12초 간격 Discord 채널 재검사와 시작 직전 전원 조회. 초기 WS 테스트 보안 쿠키 거부 FAIL → wss로 수정 후 pytest 44 passed. T01 T19~22 T29 모의 10계정과 11번째 거절, 이탈 시 시작 거절. T31 10장 모의 화면 360/768/1440px 카드 비중첩 및 Tab 이동 3 passed. 실서비스와 실제 음성 게임은 BLOCKED.
P1-3 P2-4 R12 R14 T19 T32 backend/playtest.py 및 test_playtest.py, frontend/src.tsx, demo.spec.cjs, API_SPEC.md. 재인증 후 같은 방 및 라운드 복귀, 도중 새 멤버 차단, FINISHED 방장 전용 새 방과 이전 요청 거절 PASS 모의. npm.cmd run test:e2e 4 passed (재접속 시 Windows 소켓 리셋 경고 한 건). 점수 및 추리권 유지 확인. 이후 새 방 버튼 추가, npm.cmd run lint/typecheck/build 통과. 실제 3계정 테스트 NOT_RUN.
P3-1~2 T24~25 T30 backend/pipeline.py, backend/test_pipeline.py, stt-worker/local.py. 독립 GPU 프로세스 Local.open, 무음 입력 32000바이트 파이프 응답 PASS. 철회 중 취소, 채널/봇/버전 검증, 큐 과부하 모의 PASS. .runtime/python.exe -m pytest -q 47 passed, Ruff PASS. Discord→게임 실시간 연결과 실제 mute/효과음 NOT_RUN. 공개 서버에 음성 처리 비활성.
P4-4 T33~35 backend/host.py start-web.bat stop-web.bat docs/RUNBOOK.md. 인증 웹 테스트로 전환, 중복 시작 거부 및 종료 직후 8766 비수신과 Serve 설정 비어 있음 확인, 재시작 PASS. 공개 HTTPS Edge 최초 화면 확인 및 비인증 입장 401. 실제 외부망 30분 NOT_RUN. Git 및 저장소 없음.
P4-4 T33~34 채널 재설정 후 poc/preflight.py 봇·채널·권한 PASS. stop-web.bat 및 start-web.bat 재실행, HTTPS / 200, 로그인 303, 비인증 /api/me 401 확인. 새 채널 사용자 로그인 NOT_RUN.
P3-1~4 P4-5 R07 R09 R11 R14 R15 T07~18 T23~26 T30. backend/test_full_round.py 3/6/10인 양 모드 모의 파이프라인 정산 및 원장 복구 PASS. FULL_ROUND=1 npm.cmd run test:e2e 4 passed(기존 데모, 2.8분). backend/live.py, backend/playtest.py, backend/pipeline.py, poc/room_voice.cjs, frontend/src.tsx, backend/test_live.py, API_SPEC.md, docs/RUNBOOK.md 변경. 실제 점수 경쟁 테스트용 개별 동의 및 DAVE→GPU→판정 연결. 동의 차단/철회 모의 PASS, 합성 무음 3개 GPU 파이프 PASS. .runtime/python.exe -m pytest -q 54 passed. Ruff, node --check, npm.cmd run lint/typecheck/build PASS, 업데이트 후 기본 브라우저 4 passed. stop-web.bat 후 start-web.bat 재시작. 실제 3명 음성 적발부터 정산까지 NOT_RUN. 실서버 음소거, 효과음 공존, 클라우드, 성능 게이트 NOT_RUN. 운영 배포 아님.
P0-4 P3-3 R06 R14 T27 T28 poc/mute_test.cjs 추가. preflight.py 권한 PASS, Node Gateway 3명 확인 및 SQLite 미처리 0. node --check PASS, pytest -q backend/test_integration.py backend/test_poc.py 13 passed. 대상 동의 확인 전 실제 변경 NOT_RUN.
P0-4 R06 R14 T27~28 실제 동의한 1명 정상 경로 PASS. node poc/mute_test.cjs <동의한 대상> --consented 실행. Discord 서버 mute=true 및 Gateway 이벤트 확인, 약 3초 후 mute=false 재조회, 외부 변경 감지 없음. SQLite RESTORED 및 미처리 0. 실장애 재시작·관리자 동시 변경 및 서바이벌 게임 통합 NOT_RUN.
P0-4 정정. 사용자 음소거 미작동 제보. 이전 PASS 범위는 Discord 상태 전환과 원장 복구에 한정. 실제 청취 차단은 미확인, 사용자 관측 시점 확인 필요. 공개 게임 서바이벌 음소거 미연동. 추가 변경 없음.
P0-3 P3-1~2 T23 T25 T36 인식 누락 조사. 점검 당시 세 명 모두 서버/자체 음소거 해제 및 발언 권한 정상. 개인별 누락 원인 미확정. poc/room_voice.cjs 및 frames.cjs에서 여러 패킷 길이를 20ms로 재구성하고 첫 160ms 보존 및 저음량 감지 보완. stt-worker/local.py GPU 후보 mobiuslabsgmbh/faster-whisper-large-v3-turbo, 제한 증폭/패딩/beam 3. .runtime/turbo/validated는 CUDA 실행 확인만 의미. frontend/src.tsx 라운드 발화 집계 표시. pytest 54 passed, node --test poc/frames.test.cjs 2 passed, node --check, 타입 검사와 빌드 PASS. GPU 무음/합성 입력 파이프 PASS. 실제 사용자별 인식률, 오탐 및 지연 재평가 NOT_RUN. 서버 중단 없이 다음 음성 세션에 적용.
P3-1~2 T13 T20 T23 R09 R11. backend/korean.py 및 game.py, poc/voice_receiver.py 한국어 조사·어미 허용 확장, poc/frames.cjs 및 room_voice.cjs 4초 연속 발화 경계 300ms 문맥 보존(발화량 중복 제외), frontend/src.tsx 및 API_SPEC.md 본인 구간 집계. backend/test_korean.py 및 poc/frames.test.cjs 추가 검증. .runtime/python.exe -m pytest -q 76 passed, ruff check PASS, node --test poc/frames.test.cjs 3 passed, npm.cmd run typecheck/build/test:e2e PASS 4개. 접속·음성 세션 없음 확인 후 stop-web.bat 및 start-web.bat 재시작. KWS 음향 모델과 실사용 recall, 오탐률, 지연 비교 NOT_RUN.
확장 조사 P0-3 T36. Steam Voice DecompressVoice 16kHz mono PCM16과 stt-worker/local.py 입력 형식 호환 확인. .runtime/python.exe stdin에서 backend.pipeline.Local GPU 워밍업 후 bytes([128,0])*32000 고정값 2초 분량을 1/3/6/10건 직렬 호출, 각 묶음 총 0.219/0.625/1.250/2.078초(각 1회). 실제 음성, 게임 부하, 네트워크, 정확도 및 Steam SDK 연동 NOT_RUN. 운영 코드 변경 없음.

## 2026-12-25 웹 1페이즈 순차 구현
Git과 .git 없음. 기존 서버는 꺼져 있었고 이번 작업에서 Funnel은 시작하지 않았다. 실제 계정 음소거 및 음성 수신 없음.
- P3-3~4 R06 R14 T07~09 T18 T27~28. backend/live.py, playtest.py, recovery.py, poc/room_voice.cjs, moderation.cjs. 서바이벌 별도 동의, 권한/역할 검사, SQLite 선기록, 사용자별 확인 응답과 정산 차단, 관리자 변경 감지, 종료 및 감사 기록 기반 재기동 복구 연결. backend/test_live.py, test_recovery.py, poc/moderation.test.cjs. 모의 PASS. 실제 적발과 청취 차단 및 재시작 복구 NOT_RUN. 실제 소유권 판별 제약은 RUNBOOK 참조.
- P3-1~2 R09 T23. backend/korean.py, test_korean.py, game.py. 한국어 구어체 어미 및 합성어 테스트 추가. 30초 미집계 안내. GPU Local 무음 파이프 PASS. 실사용 인식률 및 지연 NOT_RUN.
- P0-2 P3-3 R13 T26. poc/sounds.cjs, room_voice.cjs, backend/live.py. 기존 효과음 6종 대기열과 중복 억제. Node 오프라인 Opus 변환 50/25/15/15/40/75프레임 PASS, DAVE 동시 송수신 NOT_RUN.
- P4-1~4 R01 R06 R14 T19~22 T31~35. frontend/src.tsx, API_SPEC.md, docs/RUNBOOK.md. 음소거 및 복구 UI, 동의 구분, 음성 경고. 연결 종료 CancelledError 1건 FAIL 후 취소 보호 추가, pytest 82건 4회 연속 PASS. 최종 .runtime/python.exe -m pytest -q 88 passed, ruff check PASS, node --test poc/frames.test.cjs poc/moderation.test.cjs 7 passed (Node sqlite 실험 경고), node --check poc/room_voice.cjs PASS. frontend npm.cmd run lint, typecheck, build 및 test:e2e 4 passed (모의). 로컬 TestClient / 200, 미인증 join 401, /.env 404. poc/preflight.py 기본 권한 PASS. 다음 동의한 3인 이상 실전, 6/10인 부하, 30분 안정성 및 장애 실증. 운영 출시 BLOCKED.
2026-12-26 P4-4 T33~35 테스트 서버 기동 PASS (docs/PROGRESS.md만 변경). poc/preflight.py 봇·채널·권한 PASS, Ledger pending 0. start-web.bat 실행 후 공개 HTTPS curl.exe / 200, /auth/discord/login 303, 비로그인 /api/me 401 확인. 이번 기동에서 실제 OAuth 완료 및 음성 적발·음소거·복구 NOT_RUN. 다음은 동의한 3인 이상 실게임 검증.
2026-12-26 P4-4 DUO / T33~35. 현재 .env로 stop-web.bat 후 DSI_DUO_TEST=1 프로세스 한정 start-web.bat 재기동. 기본 3~10 유지. backend/game.py, playtest.py, test_game.py, test_full_round.py, frontend/src.tsx 및 dist 변경. poc/preflight.py PASS, pending 0. 최초 2건 FAIL 생성자 제한 수정 후 .runtime/python.exe -m pytest backend -q 91 PASS (양 모드 모의 라운드 포함), npm.cmd run typecheck 및 build PASS. curl.exe 공개 duo-test 표시 확인 및 200/303/401 PASS. Git 미설치. 다음 실제 2인 Discord 로그인·음성·적발·복구 NOT_RUN.
P3-3 OWNER 2026-12-26 서바이벌 소유자 참가. poc/room_voice.cjs, moderation.cjs, moderation.test.cjs, frontend/src.tsx 및 dist, backend/playtest.py. 소유자만 역할 검사 예외, 음소거 권한 및 복구 유지. node --check 및 node --test poc/moderation.test.cjs 5 PASS, npm.cmd run typecheck 및 build PASS. 접속 유지 위해 재기동 생략, 새 음성 프로세스부터 적용. Python 오류 문구는 다음 재기동 적용. 실제 소유자 적발 및 음소거 복구 NOT_RUN.
2026-12-26 P2/P3/P4 동시 발화·T16·모바일
- backend/game.py 화자별 중복 판정, backend/live.py 마감 시각 전송, poc/room_voice.cjs 및 frames.cjs 마감 전 프레임 보존 및 DSI_DUO_TEST 반영. backend/test_full_round.py, poc/frames.test.cjs 회귀 검증. 실제 누락 원인 확정 불가.
- frontend/src.tsx, style.css, ten.spec.cjs, dist. 최신 적발 우선, 상태별 표시, 소규모 카드 및 모바일 배치. 공개 HTML 신규 번들 확인.
- PASS .runtime/python.exe -m pytest backend -q 94건, ruff check import 정렬 수정 후 통과 및 test_full_round 11건 재확인. node --check poc/room_voice.cjs 및 node --test poc/frames.test.cjs poc/moderation.test.cjs 9건. npm.cmd run typecheck, build -- --no-emptyOutDir, npm.cmd test 5건 PASS (이전 종료 시 WinError 10054, 재실행 정상).
- BLOCKED 웹 연결 1개 유지 중, 방 초기화 승인 전 Python 재기동 보류. NOT_RUN 실제 Discord 동시 발화·음소거·복구. 재기동 후 3초 정산 내 양쪽 판정 확인 필요.
2026-12-27 P3/P4 T33 사용자 승인 후 stop-web.bat 및 DSI_DUO_TEST=1 start-web.bat 재시작 PASS. 동시 적발 수정 반영. Ledger pending 전후 0, poc/preflight.py 봇·채널·권한 PASS. curl.exe 공개 HTTPS / 200, 로그인 303, 비로그인 /api/me 401, duo-test 확인. 변경 파일 docs/PROGRESS.md. 실제 Discord 동시 발화·음소거·복구 NOT_RUN. 다음은 동의한 참가자 실게임 확인.

### 2026-12-27 P2/P3/P4 · T02~06, T20, T33 동의·준비·주제별 단어
- 사용자 확정에 따라 다른 참가자 한글 표시명 허용. GAME_RULES.md, API_SPEC.md 갱신. backend/game.py, topics.py, playtest.py, test_topics.py, test_live.py. 자동 배정·교체 시 17개 키워드 묶음 우선, 미매칭·소진 시 160개 표현 및 다른 참가자 표시명. 직접 입력 우선. 질문 초안은 타인 추천에서 제외.
- frontend/src.tsx, style.css, ten.spec.cjs 및 dist. 동의와 준비 한 번에 처리, 같은 방·모드 재경기 동의 유지, 철회 및 모드 변경 보호. 준비 배지·대기 명단, 질문 동시 확정, 원클릭 자동·호칭 선택.
- PASS .runtime/python.exe -m pytest backend -q 98건, ruff check 수정 후 PASS. npm.cmd run typecheck 및 build -- --no-emptyOutDir PASS. npm.cmd test 최초 버튼 명칭 충돌 1 FAIL 수정 후 6 PASS. 데모 브라우저 종료 시 Windows 10054 경고 발생. Git 미설치.
- PASS poc/preflight.py, 웹 연결 및 음성 프로세스 없음 확인 후 stop-web.bat 및 DSI_DUO_TEST=1 start-web.bat. curl.exe 공개 페이지/신규 JS 200, 로그인 303, 비인증 401. pending 0.
- NOT_RUN 실제 Discord 재경기 동의 흐름 및 새 단어 인식률, 동시 음성 판정과 복구. 다음은 동의한 사용자와 실제 채널 검증.

### 2026-12-27 P2/P3/P4 T02~06, T20, T33 개인화 및 준비 통합
- backend/habits.py, actor.py, pipeline.py, game.py, playtest.py, main.py, test_habits.py, test_live.py. 옵트인 후 고정 어휘 구간당 1회 집계. 로컬 habits.sqlite 서버·계정 분리, 삭제·재시작 모의 검증. 3회부터 개인화, 가중치 40/30/20/10. 새 설정은 본인만 노출.
- frontend/src.tsx, style.css, demo.spec.cjs, ten.spec.cjs, dist, API_SPEC.md, UI_SPEC.md, GAME_RULES.md. 선택 및 입력 후 350ms 초안 저장, 준비 한 번에 질문과 금칙어 제출. 자동 지정·준비 취소 지원.
- PASS .runtime/python.exe -m ruff check backend, .runtime/python.exe -m pytest backend -q 101건, npm.cmd run typecheck, npm.cmd run build -- --no-emptyOutDir, npm.cmd test 6건. Git 미설치. 접속자, 음성 프로세스, 미복구 기록 없음 확인 후 stop-web.bat, DSI_DUO_TEST=1 start-web.bat 재시작. curl.exe 루트 및 JS 200, 로그인 303, 비로그인 401. poc/preflight.py PASS. pending 0.
- NOT_RUN 실제 Discord 동시 발화, 누적 통계 품질, 실사용 재접속 및 음소거 복구. 다음은 개별 동의자 실게임 검증.
2026-12-27 P4-1~3 T34 첫 화면 간소화. frontend/src.tsx, style.css, dist 변경. npm.cmd run typecheck, build -- --no-emptyOutDir, npm.cmd test 6건 PASS. Edge에서 공개 주소 비로그인 제목 및 Discord 로그인만 표시 확인. 테스트 데이터 및 모의 Discord 상태로 앱 화면 32종 PC·모바일 64 PNG 캡처(.runtime/ui-preview), screens.html 전체 이미지 디코딩, screenshots.zip CRC PASS. 실제 OAuth 외부 승인 화면, 실통화 및 기기 검증 NOT_RUN. Git 미설치.
2026-12-27 P4-1~3 T34 Discord 계정 아바타. backend/oauth.py, playtest.py, test_live.py, API_SPEC.md, frontend/src.tsx, style.css, ten.spec.cjs, dist. identify 프로필 및 기본 아바타, 로딩 오류 시 첫 글자 적용. ruff check PASS, pytest backend -q 첫 실행 데모 WS 종료 CancelledError 1회, 전체 재실행 101 PASS. npm.cmd run typecheck, build -- --no-emptyOutDir, npm.cmd test 6 PASS. 웹/음성 연결 및 pending 없음 확인 후 stop-web.bat 및 DSI_DUO_TEST=1 start-web.bat 재기동. 실제 사용자 OAuth 사진 로드 NOT_RUN. 다음 로그인 후 확인.
2026-12-27 P4-1~3 T34 서버별 프로필. backend/oauth.py, backend/test_live.py, backend/test_oauth.py, API_SPEC.md. 음성 채널 확인 후 서버 멤버 정보 우선, 부분 응답이면 봇으로 해당 계정만 추가 조회. ruff check backend, pytest backend -q 101 PASS. Edge 테스트 아바타 32상태 64장 .runtime/guild-preview, guild-screens.html 전체 디코딩 및 guild-screens.zip CRC PASS. 접속자 및 음성 프로세스 없음, pending 0 확인 후 stop-web.bat 및 DSI_DUO_TEST=1 start-web.bat. curl.exe 200/303/401 PASS. 실제 서버별 프로필 로그인 NOT_RUN. 다음은 실제 로그인 후 별명·사진 확인. Git 미설치.
2026-12-27 P4 T02~06 frontend/src.tsx, style.css, ten.spec.cjs, dist 변경. 금칙어 입력칸과 자동 생성으로 통합, 준비로 제출. npm.cmd run typecheck, build -- --no-emptyOutDir, npm.cmd test 6 PASS. 모의 생성·재생성·수정·제출 및 PC/모바일 캡처 .runtime/input-preview. 데모 종료 시 WinError 10054 경고. 실제 Discord 플레이 NOT_RUN.
2026-12-27 P4-1~3 T02~06 UI 개편. frontend/src.tsx, style.css, public/assets/secret.svg, ten.spec.cjs, dist. 데스크톱 두 열과 모바일 단일 열, 준비 목록, 질문·타이머, 추리 및 결과 기록 개선. npm.cmd run typecheck, build -- --no-emptyOutDir PASS. npm.cmd test 최초 상단/카드 아바타 중복 선택 3 FAIL, 범위 수정 후 6 PASS. Edge 모의 32상태 PC·모바일 .runtime/studio-preview, studio-screens.html, studio-screens.zip. 실제 사용자 Discord 및 실기기 NOT_RUN. git 미설치.
2026-12-27 WEB-EXPORT. GitHub zngsm/say_nothing 공개 빈 저장소. 원본 런타임과 웹 서버 유지. .runtime/web-export-1227/source 분리 사본, README 및 제외 규칙 추가, 테스트 가명·NumPy 잠금 보완. MinGit git diff --cached --check, gitleaks git --redact, .env 값 대조, git archive ZIP 81파일 CRC PASS. 사본 pytest backend 101 PASS, node --test 9 PASS, npm ci --offline, lint, typecheck, build PASS. 로컬 커밋 849036d5. GitHub CLI 미인증으로 push BLOCKED. 다음은 로그인 후 별도 사본 publish.ps1로 빈 저장소 확인, 전송 및 SHA 검증.
2026-12-27 WEB-EXPORT PASS. 사용자 GitHub 인증 완료 후 publish.ps1 실행. 신규 main 푸시 및 gh api commits/main 원격 SHA 849036d5d8c0e2cf9998ff5d06856b1d8ff20e5e 일치 확인.

2026-12-27 WEB-EXPORT GitHub 첫 CI Windows Prettier 줄바꿈 FAIL, 별도 사본 .gitattributes 보완 후 main 3168389 run 52081910210 PASS. Steam don-t_do_that 비어 있음 확인, 변경 없음.

2026-12-27 P3/T23~29 자동 음성 채널 선택 실험. backend/directory.py, oauth.py, playtest.py, live.py, actor.py, recovery.py, test_directory.py, poc/directory.cjs, room_voice.cjs, frontend/src.tsx, start-web-auto.bat, API_SPEC.md, LOCAL_HOSTING.md. Gateway 로그인 위치와 REST 대조, 서버당 방 1개, 음성 슬롯 1개, 복구 범위 및 채널별 방 분리. 실제 Gateway 연결 및 존재하지 않는 ID 조회 PASS (음성 미수신). 모의 서로 다른 서버/채널과 Room ID 무단 구독 거절, 슬롯 경쟁·해제, 이동 후 입장 거절 확인. ruff check, pytest backend -q 102 PASS, node --test 9 PASS, npm.cmd run lint/typecheck/build 및 npm.cmd test 6 PASS. 신규 자동 모드는 로컬 별도 실행 옵션. 기본 실행 및 현재 접속 범위 유지. 실제 복수 서버 OAuth, DAVE, STT, 채널 이동, 음소거 복구 NOT_RUN. 다음은 범위 확장 승인 후 테스트 서버 두 곳에서 실증.
2026-12-27 P3/T23~29 사용자 승인으로 모든 설치 서버 자동 연결 및 PC당 음성 1게임 적용. 변경 파일 docs/PROGRESS.md. pytest backend/test_directory.py -q 1 PASS (모의). 연결·음성 프로세스·미복구 건 없음 확인 후 stop-web.bat 및 DSI_DUO_TEST=1 start-web-auto.bat 실행 PASS. curl.exe HTTPS 홈 200, 로그인 303, 비인증 API 401, Ledger.pending 0 PASS. 실제 두 서버 로그인·동시 시작 제한·종료 후 다른 서버 시작·DAVE/STT/음소거 복구 NOT_RUN, 다음은 동의한 참가자 실증.

P3-Discord 명령어 T23~29. backend/directory.py, playtest.py, test_directory.py, poc/commands.cjs, directory.cjs, directory.test.cjs, LOCAL_HOSTING.md 변경. Gateway 명령과 조회 분리, 웹 첫 참가자 방장 유지, 음성 위치·방장 확인 후 기존 종료 처리. ruff check backend 초기 BLE001 FAIL 후 예외 범위 수정 PASS. pytest backend -q 102 PASS, 수정 후 pytest backend/test_directory.py 1 PASS. node --test frames.test.cjs moderation.test.cjs 9 PASS 및 node --test poc/directory.test.cjs 1 PASS (모의). start-web-auto.bat 재시작, node commands.cjs --register 및 조회 4개 OK, HTTPS curl 200/303/401, 미복구 0 PASS. 실제 Discord 명령 호출과 공유 버튼 표시, 두 서버 간 음성 인식·종료 후 음소거 복구 NOT_RUN. 다음은 동의한 사용자 실전 검증.

2026-12-28 P3/P4-HOST 방장 이양 T23~29. backend/game.py, actor.py, playtest.py, test_game.py, test_directory.py, frontend/src.tsx, demo.spec.cjs, API_SPEC.md 변경. 대기·플레이·일시정지·종료 화면에서 방장 선택 후 확인. 채널 재검사, 이의제기 대리인 및 퇴장 승계 수정. ruff check backend, pytest backend -q 103 PASS. npm.cmd run typecheck/lint/build 및 npm.cmd test 모의 Edge 6 PASS. 타 채널 거부, 이전 방장 권한 회수, 새 방장 시작 및 Discord 종료 모의 확인. 빈 서버 start-web-auto.bat 재시작 후 HTTPS 홈/로그인/me/새 JS 200/303/401/200 PASS. 실제 Discord 이양 후 음성 진행과 /종료 NOT_RUN. 다음은 동의한 두 참가자로 실증.
2026-12-28 P4 적발 공표. frontend/src.tsx, style.css, ten.spec.cjs, poc/sound.py. 3.2초 배너, 최대 3건씩 표시, 기존 로그 재알림 방지, Discord 적발음 0.3초 이중 타격. npm.cmd run typecheck/build PASS, Playwright 6 passed (PowerShell stderr 파이프 종료값 1), pytest backend/test_integration.py 5 PASS, ruff PASS. .runtime/hit-preview.png 및 hit-preview.wav 미리보기 생성. 빈 테스트 서버 재시작. 실제 Discord 재생 음량과 동기화 NOT_RUN.

2026-12-28 BET01~03 내기 모드. backend/actor.py, game.py, korean.py, playtest.py, test_bet.py, test_directory.py, frontend/src.tsx, style.css, demo.spec.cjs, GAME_RULES.md, API_SPEC.md, UI_SPEC.md, TEST_PLAN.md 변경. 무제한 시간·라운드, 반복·다중 단어 집계, 방장 교체·누적·종료, 본인 단어 보호, 최다 동률 및 0회, 단어별 집계. 기존 경쟁·서바이벌 유지.
PASS ruff check backend, pytest backend -q 105건(가상 24시간·15라운드·모의 2인 Discord 종료 포함), node --test frames/moderation/directory 10건, npm.cmd run typecheck/lint/build, npm.cmd test Edge 6건(3인 모바일 누적→교체→종료, 브라우저 종료 시 WinError 10054 경고). .runtime/bet-0.png, bet-1.png, bet-2.png, bet-end.png 로컬 모의 캡처. 빈 테스트 서버 start-web-auto.bat 재가동 PASS. HTTPS 홈/로그인/me/JS 200/303/401/200, 미복구 0.
NOT_RUN 실제 Discord 장시간 다른 게임 병행 DAVE/STT, 효과음과 음성 정확도. 다음은 동의한 참가자로 실증. 기존 24시간 웹 인증과 인메모리 방, PC당 음성 1게임 제한 유지.

2026-12-28 BET04 내기 블라인드 집계·음소거 제외. backend/game.py, live.py, test_bet.py, poc/room_voice.cjs, frontend/src.tsx, ten.spec.cjs, API_SPEC.md, GAME_RULES.md, UI_SPEC.md, TEST_PLAN.md. Discord voiceStateUpdate 및 초기 음소거 비트마스크 전달, 개인별 진행시간에서 음소거 제외. 기준 300초 이상·1% 미만 +3점 한 번. 실시간 적발 및 이의 제기 비활성, 종료 후 순차 공개와 점수 구분.
FAIL 최초 재개 테스트 epoch 누락과 ruff C408 수정. PASS ruff check backend, pytest backend -q 108건, node --check poc/room_voice.cjs, npm.cmd run lint/typecheck/build, npm.cmd test Edge 7건. 빈 테스트 서버 start-web-auto.bat 재시작 후 HTTPS 200/303/401/200. NOT_RUN 실사용 Discord 음소거 전환·인게임 동시 사용, 다음은 동의한 실사용자 검증.
2026-12-28 P4-GUIDE 모드별 규칙 안내. frontend/rules.json, src.tsx, style.css, demo.spec.cjs, poc/directory.cjs, directory.test.cjs, UI_SPEC.md 변경. node --test poc/directory.test.cjs 1 PASS, npm.cmd run typecheck/lint/build 및 npm.cmd test 7 PASS. 360px 펼침과 참가자 모드 변경 확인, .runtime/rules-mobile.png 캡처. 빈 서버 start-web-auto.bat 재시작 PASS. 실제 Discord /도움말 호출은 NOT_RUN, 다음은 실제 표시 확인.
2026-12-28 BET05 내기 100점 시작·고득점 우선·공동 최저점 벌칙. backend/game.py, test_bet.py, frontend/src.tsx, rules.json, demo.spec.cjs, ten.spec.cjs, GAME_RULES.md, API_SPEC.md, UI_SPEC.md, TEST_PLAN.md 변경. ruff check backend, pytest backend -q 109 PASS, npm.cmd run typecheck/build 및 npm.cmd test 7 PASS, node --test poc/directory.test.cjs 1 PASS. 빈 테스트 서버 start-web-auto.bat 재시작. 실 Discord 도움말과 실제 플레이 결과 NOT_RUN.
2026-12-28 P3-GUIDE 첫 참여 안내. poc/commands.cjs, directory.cjs, directory.test.cjs, LOCAL_HOSTING.md. node --test directory.test.cjs PASS (두 명령 동일 응답, 음성 미입장, 1491자). 빈 서버 start-web-auto.bat 재시작 및 HTTPS 200 PASS. node commands.cjs --register 후 5개 명령 조회 OK. Discord 애플리케이션 description만 수정 후 GET 일치 PASS. 실제 클라이언트 프로필 및 /도움 렌더링 NOT_RUN.
2026-12-29 P3-CMD 서버 내 명령 미표시 대응. 대상 서버 권한 및 명령 제한 조회. 기존 서버 전용 명령 0건 확인 후 Discord REST POST로 기존 전역 명령 5개를 해당 서버에만 추가 등록. GET 재조회 이름과 범위 5건 PASS. 전역 설정 유지. 변경 파일 docs/PROGRESS.md. Discord 클라이언트 목록 노출과 실제 호출은 NOT_RUN. 다음은 사용자 화면 확인.
2026-12-29 P3-CMD-AUTO/T27 서버 명령 자동 보충 및 서바이벌 역할 제한 제거. poc/guild_commands.cjs, directory.cjs, directory.test.cjs, moderation.cjs, moderation.test.cjs, room_voice.cjs, mute_test.cjs, frontend/src.tsx, backend/playtest.py, LOCAL_HOSTING.md. Discord REST 최초 조회 429 후 discord.js REST 재시도 성공. 두 서버 각각 5명령 재확인. node --check room_voice/mute_test, node --test directory/moderation/frames 11 PASS, ruff check backend, pytest test_live/test_integration/test_full_round 18 PASS, npm.cmd run typecheck/lint/build PASS. 사용자 승인 재시작 후 HTTPS 200/303/401/200, Gateway 프로세스 1개, Ledger 미복구 0. NOT_RUN 새 서버 실초대, 사용자별 목록 표시, 실제 소유자·상위 역할 음소거와 복구. 다음은 동의한 참가자 실증.

2026-12-29 HUB01~04 쟈스민 게임센터. backend/party.py, game.py, playtest.py, test_party.py, test_directory.py, frontend/index.html, center.tsx, center.css, src.tsx, package.json, demo.spec.cjs, center.spec.cjs, poc/commands.cjs, directory.cjs, directory.test.cjs, PRD.md, GAME_RULES.md, API_SPEC.md, UI_SPEC.md, TEST_PLAN.md. 기존 금칙어 + 7개 게임·도구. 최초 린트 문제 수정 후 ruff check backend, pytest backend -q 115 PASS, node --test 11 PASS, npm.cmd run typecheck/lint/build, npm.cmd test Edge 9 PASS(종료 시 WinError 10054 경고). 3세션 실제 데모 전환, 첫 화면 모의 OAuth, 가상 시계 선착순 10문제. .runtime/center-390.png, center-1366.png, quiz.png, game-0~6.png. 빈 테스트 서버 start-web-auto.bat 재가동, HTTPS 200/303/401/200, /게임 전역 및 2서버 6명령 조회 PASS. 신규 실 Discord 로그인 후 다인 플레이·지연 환경 퀴즈 판정 NOT_RUN. 다음은 실기 검증. Steam 별도 유지.
2026-12-29 SOLO01 혼자 UI 체험. backend/main.py, solo.py, test_solo.py, frontend/src.tsx, center.tsx, center.css, solo.spec.cjs, LOCAL_HOSTING.md, API_SPEC.md. 첫 TestClient 상대 경로로 Host 거절 FAIL, 실제 로컬 WS 주소 반영 후 pytest test_solo/test_contract/test_party 8 PASS. ruff check backend, npm.cmd run typecheck/lint/build, playwright test solo.spec.cjs 1 PASS (모든 메뉴, 가상 투표, 퀴즈, 적발). start-demo.bat 실행. .runtime/solo-list.png 및 solo-quiz.png. 실제 음성·Discord 연동은 체험 범위 밖 NOT_RUN.


## 2026-12-29 HUB05~07 변경 사항 (이전 내용보다 우선)

- HUB05~07 PASS 로컬 구현. frontend/center.tsx, center.css, demo.spec.cjs, solo.spec.cjs, center.spec.cjs, poc/directory.cjs, backend/party.py, playtest.py, test_party.py, test_directory.py 및 PRD/GAME_RULES/API_SPEC/UI_SPEC/TEST_PLAN 갱신. 퀴즈 숨김, 지목·밸런스 연속 질문, 주제 선택 및 바보라이어 적용.
- PASS python -m pytest backend -q --tb=short 119건, python -m ruff check backend, node --test poc/directory.test.cjs 2건. JSX 및 선언 순서 오류 수정 후 frontend npm run typecheck, lint, build -- --no-emptyOutDir 통과.
- PASS node .runtime/check-solo-offline.cjs. 초기 테스트 종료 지연을 정리 코드로 수정 후 Edge 390×844에서 로컬 파일과 파이프로 목록 7종, 바보라이어 과일 투표·결과, 지목과 밸런스 각 5문제·기록 검증. 종료 코드 0.
- OPS PASS 사용자 요청으로 stop-web.bat 및 체험 프로세스 종료. Get-NetTCPConnection 8765/8766 Listen 0. NOT_RUN 실 Discord 및 다중 기기 E2E. 다음 실행 요청까지 서버 중지 유지.


## 2026-12-29 HUB08 라이어 세부 주제

PASS HUB08 라이어 출제 개선. backend/liar_words.py에 32개 대주제 261쌍 구성. backend/party.py에서 세부 주제와 지정 조합 순으로 추첨. 기존 categories 계약 유지. backend/test_party.py, GAME_RULES.md, TEST_PLAN.md 갱신. python -m ruff check backend 통과, python -m pytest backend -q --tb=short -x 186건 통과. node .runtime/check-solo-offline.cjs Edge 390px에서 3게임 통과, .runtime/party-lobby.png 확인. 8765 및 8766 Listen 0. NOT_RUN 실제 Discord 다인 플레이와 체감 난이도는 다음 실행 요청 후 확인.

## QA07 2026-12-29 공개 목록 7종 오프라인 품질 점검
- 변경 파일 backend/quality_audit.py, docs/PROGRESS.md. 게임 로직 변경 없음.
- PASS python -X utf8 -m backend.quality_audit (seed 20261229). 각 인원 및 팀 수 조합별 5000회, 기대 확률 대비 최대 절대 차이 팀 1 소속 1.61%p, 사다리 첫 칸 0.96%p, 룰렛 1.02%p, 라이어 1.19%p. 모두 5표준오차 이내. 경로 일치 및 팀 인원 차이 1 이하. 지목·밸런스 한 판 중복 없음.
- 품질 주의. 인접 1000판 쌍에서 20문제 중 지목 13.327개, 밸런스 13.31개 평균 재출제. 금칙어 기본 13문항 후보 10~12개, 겨울 운동 질문 첫 추천 축구. 라이어 주제 고정 시 조합별 확률 6.67~16.67%.
- PASS python -m pytest backend -q --tb=short 186건. 검사 스크립트 린트 2건 수정 후 python -m ruff check backend 통과. 두 포트 중지 확인.
- NOT_RUN 실제 Discord STT 및 체감 난이도, 승률과 선택 쏠림. 다음 검증은 실제 참가자 플레이 필요.

## QA08 2026-12-29 금칙어 세부 질문 추천
- backend/prompts.py, backend/topics.py, backend/game.py, backend/test_topics.py 수정. 기존 13문항에 20개 주제별 7문항씩 추가. 기본 문구 일치 후 세부 키워드, 기존 일반 주제 순으로 후보 조회. 말버릇 저장 어휘와 추첨 비율 유지.
- PASS python -m pytest backend -q --tb=short 194건, python -m ruff check backend 통과. python -X utf8 -m backend.quality_audit 153문항별 후보 10~15개, 빈 목록 0건. 학습 이력 없는 10인 배정과 첫 적발 교체를 세부 질문 7개로 확인.
- NOT_RUN 실 Discord 음성 및 난이도. 사용자 질문은 키워드에 따라 오분류 가능. 다음 단계 라이어 조합 품질 개선.


## QA09~13 2026-12-29 콘텐츠 및 재경기
- QA09 PASS backend/liar_words.py, backend/party.py. 32개 대주제의 같은 세부 그룹 안에서 1038쌍 구성. 배경지식이 필요한 그룹의 연속 출제 완화. 난이도는 편집상 추정.
- QA10~11 PASS backend/poll_bank.py, backend/party.py, frontend/center.tsx. 지목 30개 기존 + 30상황 × 9행동. 밸런스 30개 기존 + 50상황 × 10선택지 조합. 결과에 질문 표시.
- QA12 PASS backend/game.py, backend/party.py, backend/test_party.py, backend/test_topics.py. 같은 방 재경기용 메모리 이력만 사용. GAME_RULES.md, TEST_PLAN.md 갱신.
- QA13 PASS backend/quality_audit.py. python -X utf8 -m backend.quality_audit 5/10/15/20 각각 1000개 인접 판 쌍에서 지목·밸런스 동일 문항 반복 0. 팀 2.06, 사다리 1.65, 룰렛 0.97, 라이어 1.39%p 최대 편차. python -m pytest backend -q --tb=short 198 통과. ruff check backend, frontend npm run typecheck, lint, build -- --no-emptyOutDir 통과. node .runtime/check-solo-offline.cjs 모바일 Edge 3게임 PASS.
- NOT_RUN 실제 Discord 다인 플레이, STT, 체감 난이도 및 선택 비율. 다음 검증은 실제 플레이. 서버 재시작·공개 없음.

## QA14 7게임 오프라인 추가 검증
- PASS node --test poc/*.test.cjs 11건. .runtime/check-seven.cjs 로컬 검증 도구에서 중복 선언 수정 후 node .runtime/check-seven.cjs 320, 390, 1280 각각 통과. Edge에서 정적 빌드와 Solo 파이프 연결. 목록·파티 6종 결과·금칙어 모의 적발 2건 표시 시 페이지 가로 넘침 및 브라우저 예외 없음. 파티 6종 다시 하기 대기실 복귀, 지목·밸런스 재시작 확인.
- 게임 코드 변경 없음. 포트 8765/8766 Listen 0. NOT_RUN 서버 경유 멀티클라이언트·10인 브라우저·실 Discord 및 실제 모바일 기기. 다음 서버 실행 시 검증.

## UI15 인게임 질문 강조
- frontend/src.tsx, style.css, center.tsx, center.css, UI_SPEC.md. 질문 확대, 진행 중 중복 설명 축소, 적발 기록 접기, 모의 적발 버튼 아래로 이동.
- PASS JSX 괄호 오류 수정 후 frontend npm run typecheck, lint, build -- --no-emptyOutDir 성공. node .runtime/check-focus.cjs 320, 390, 1280 각각 7종 Edge 오프라인 통과. NOT_RUN 실 Discord 다중 접속과 실기기, 이전 기록 펼치기와 이의 제기 종단 검증. 다음 실서버 테스트에서 확인.

## QA16 친구 대화형 질문
- backend/prompts.py 금칙어 기본 질문 40개 교체 및 단어 보강. backend/party.py 지목 10개, 밸런스 10개 추가. 총 153/310/540개.
- PASS python -m backend.quality_audit 지목 및 밸런스 인접 판 평균 중복 0. test_prompt_quality에서 후보 중복 발견 후 제거, python -m pytest backend -q --tb=short 198 통과, ruff check backend 통과. node .runtime/check-focus.cjs 320, 390, 1280 Edge 7종 재검증 통과. 서버 OFF. NOT_RUN 실제 다인 플레이 재미 및 STT.

## OPS 자동 채널 서버 기동
- PASS start-web-auto.bat 실행, 봇 디렉터리 초기화 후 8766 수신, HTTPS 홈 및 최신 빌드 확인. 코드 변경 없음.
- NOT_RUN 외부 기기 로그인과 실제 음성 게임. 다음 단계 Discord /게임 참여 확인.

## OPS /도움말 무응답 복구
- FAIL 기존 웹 및 봇 프로세스 없음, HTTPS 연결 실패. 종료 원인 미확정.
- PASS Win32_Process.Create로 창 숨김 start-web-auto.bat 독립 기동. 디렉터리 준비 및 포트 8766, HTTPS 200 확인. node --test poc/directory.test.cjs 모의 2건 통과. 코드 변경 없음.
- NOT_RUN 실제 Discord 사용자 명령 재호출. 다음 확인은 /도움말.


## 2026-12-29 Q17 공통 질문 선공개 및 합성어 판정 (이전 규칙 대체)

- T03~06, T23 PASS 로컬 구현. backend/game.py, solo.py, korean.py, habits.py 및 test_game, test_topics, test_directory, test_boundaries, test_habits, test_korean, test_poc, test_bet, test_full_round 변경. frontend/src.tsx, style.css, rules.json, demo/solo/ten.spec.cjs 변경. PRD, API_SPEC, GAME_RULES, DISCORD_STT, UI_SPEC, TEST_PLAN 갱신.
- 무제한 Discord 상의 후 방장 공개와 60초 배정으로 변경. 내기는 배정부터. 합성어 연속 포함 판정, 추리·학습 범위 유지. 초기 내기 계약 테스트에서 질문 제출 거절을 확인하고 기대값 수정.
- PASS python -m pytest backend -q --tb=short 207건, python -m ruff check backend, node --test poc/*.test.cjs 11건. frontend npm run typecheck, lint, build -- --outDir ../.runtime/question-dist --no-emptyOutDir 성공. node .runtime/check-question.cjs 320/390/1280 Edge 7종, .runtime/question-check/playwright.config.cjs로 별도 빌드에 ten.spec.cjs 모의 6건 통과.
- NOT_RUN 실제 음성 STT·실서버 적용. 기존 서버 접속 보호를 위해 별도 빌드만 생성. 승인 후 기존 서버 안전 종료, frontend 정식 경로 빌드 및 자동 채널 재기동 필요.


## HUB18 2026-12-29 라이어 최종 추리 (기존 투표 즉시 종료 규칙 변경)
- Q17 OPS PASS 승인 후 정상 종료, frontend npm run build -- --no-emptyOutDir, start-web-auto.bat 재기동. 미복구 0건, 홈 200.
- HUB18 PASS backend/party.py, solo.py, test_party.py, frontend/center.tsx, demo.spec.cjs, solo.spec.cjs 및 GAME_RULES, API_SPEC, UI_SPEC, TEST_PLAN 수정. 일반·바보라이어 모두 라이어가 단독 최다 득표자라면 30초 동안 한 번만 시민 제시어를 맞힐 수 있다. 정답이면 라이어 역전승, 오답이나 시간 초과면 시민 승리. 동률·오지목은 즉시 라이어 승리. 추리 중에는 제시어를 숨긴다.
- python -m pytest backend -q --tb=short 217건, ruff check backend, frontend typecheck/lint/build PASS. node .runtime/check-liar.cjs 390 모의 바보라이어 역전 등 7종 통과. 웹 연결 0 및 음성 작업 미실행 확인 후 추가 재기동, HTTPS 홈 및 index-D_gHngVq.js 200, 봇 디렉터리 실행, 미복구 0건. NOT_RUN 실제 Discord 다인 역전 및 음성 인식. 다음 확인은 실사용 테스트.


## HUB19 2026-12-30 발음 게임
- HUB19 로컬 PASS. backend/pronunciation.py, party.py, game.py, live.py, pipeline.py, playtest.py, solo.py, test_pronunciation.py, test_directory.py. frontend/center.tsx, center.css, src.tsx, center.spec.cjs, solo.spec.cjs 및 poc/directory.cjs 변경. PRD, GAME_RULES, DISCORD_STT, ARCHITECTURE, UI_SPEC, API_SPEC, TEST_PLAN 갱신.
- 음성 동의 응답이 스냅샷인 점을 반영해 통합 테스트 수정. python -m pytest backend -q --tb=short 250건, ruff check backend, node --test poc/*.test.cjs 11건, frontend typecheck/lint/build -- --outDir ../.runtime/pronounce-dist --no-emptyOutDir PASS. node .runtime/check-pronounce.cjs 320/390/1280 Edge 모의 8종 PASS.
- NOT_RUN 실제 DAVE 발화자 분리·한국어 발음 정확도·지연 측정. 현 단계 별도 빌드. 기존 서버 재시작 전 사용자 승인 대기. 다음은 두 명 이상 동의한 실제 채널에서 판정 확인.


## HUB20 2026-12-30 발음 게임 판정
- HUB20 PASS 로컬. backend/pronunciation.py, live.py, test_pronunciation.py, poc/room_voice.cjs, frontend/center.tsx, GAME_RULES, DISCORD_STT, API_SPEC, UI_SPEC, TEST_PLAN. 발음 게임에서 카드의 허용 표기와 ㅐ·ㅔ 차이를 인정한다. 표기에서 벗어난 반복, 다른 발음 또는 순서, 미완독은 실패다. 읽기 시작 후 인식된 두 음성 구간 사이에 카드 내부 1.5초, 카드 사이 3초 이상 공백이 있으면 실패로 판정한다. 전체 미인식 시 기존처럼 재시도한다. 시간 기준은 실사용 조정 전 초기값이다.
- python -m pytest backend -q --tb=short 264건, ruff check backend, node --check poc/room_voice.cjs, node --test poc/*.test.cjs 11건, frontend typecheck/lint 및 별도 빌드 통과. node .runtime/check-fluency.cjs 320/390/1280 실패 사유 표시 등 Edge 8게임 통과.
- NOT_RUN 실 Discord 음성 반복·멈춤·발음 인식률. 배포 및 재시작 보류. 다음 검증은 승인 후 실제 참가자 발화로 진행.


## HUB21 2026-12-30 발음 카드 자유 배치 (기존 방향 강제 규칙 대체)
- HUB21 PASS backend/reading_cards.py, pronunciation.py, playtest.py, solo.py, test_pronunciation.py 및 frontend/center.tsx, center.css, solo.spec.cjs 변경. GAME_RULES, API_SPEC, UI_SPEC, TEST_PLAN 갱신. 발음 게임은 300장을 난이도·연결성 가중치 없이 무작위로 섞는다. 실패해도 덱은 유지하며 모두 소진하면 다시 섞는다. 첫 장은 즉시 배치한다. 이후 현재 차례의 사람은 새 카드를 양끝 또는 기존 카드 사이에 배치한다. 무작위 방향은 버튼 강조에만 쓰며 위치 선택은 자유다. 배치 전에는 시간 제한과 음성 인식이 없고 재추첨할 수 없다.
- python -m pytest backend -q --tb=short 538건, ruff check backend, frontend typecheck/lint/build -- --outDir ../.runtime/pronounce-dist --no-emptyOutDir 통과. node .runtime/check-place.cjs 320/390/1280 각각 양끝과 중간 확인, Edge 모의 8종 PASS.
- NOT_RUN 실제 Discord 발음 정확도 및 서버 배포. 별도 빌드만 생성. 승인 후 서버 재시작과 실제 테스트 필요.


## REJOIN01 2026-12-30 접속 복구
- REJOIN01 로컬 PASS. backend/playtest.py, test_playtest.py, test_directory.py, frontend/src.tsx, rejoin.spec.cjs, poc/directory.cjs, directory.test.cjs, API_SPEC/UI_SPEC/TEST_PLAN. 디렉터리 503이면 Discord REST로 재검증한다. 확인 불가 시에는 접근을 중단한다. 기존 계정 전용 복귀 요청과 개인 복귀 링크 및 사유별 오류 안내 추가.
- 초기 한 계정 집중 테스트에서 429 발생. 서버 제한 유지, 복귀 검증을 두 참가자로 분리. python -m pytest backend -q --tb=short 538건, ruff check backend, node --test poc/*.test.cjs 11건 통과. frontend typecheck/lint 및 .runtime/rejoin-dist 별도 빌드 PASS. Playwright .runtime/rejoin.config.cjs Edge 모의 연결 종료 후 429 재시도, 새로고침 후 동일 게임 4번 문제 복귀 통과.
- 과거 사고의 직접 원인 미확정. NOT_RUN 실제 Discord/Funnel 다중 접속과 배포. 현재 실행 중인 서버는 변경하지 않음. 다음 검증은 승인 후 재시작 및 실제 복귀 확인.

## JOIN02 · 2026-12-30 중간 참여와 이탈
- JOIN02-A / REJOIN01 확장 PASS. backend/membership.py, game.py, party.py, playtest.py. 마지막 웹 연결 또는 음성 채널 이탈 감지 후 60초 복귀 유예, 명시적 퇴장·방장 위임·내보내기·대기/승인과 최소 인원 처리. 내기는 이탈자의 누적 적발·벌점을 최저점 집계에 포함하고 합류 전 시간은 제외. 마지막 인원까지 나가면 방 폐기. 대기자 포함 정원 10명. 대기자에게는 참여 정보만 제공.
- JOIN02-B / T02~T18 관련 회귀 PASS. backend/test_membership.py 14건. .runtime/python.exe -X utf8 -m pytest backend/test_membership.py -q --tb=short. 게임별 합류와 지목 재투표, 라이어 무효, 발음 순서, 점수 보존, 인증 및 세션 검사. 모의 수신기를 사용해 내기 실제 PLAYING 상태에서 승인 후 명단 재연결과 자기 단어 비공개를 검사. 음성 수신기가 먼저 끊긴 경우를 모의해 채널 복귀 후 재연결 확인. 만료 테스트 유예는 1초로 축소.
- JOIN02-C / UI PASS. frontend/src.tsx, center.tsx, center.css, rejoin.spec.cjs. 대기 화면·참가자 메뉴·직전 점수와 이탈자 표시. 추첨 결과는 당시 순서로 유지. Node --test poc/*.test.cjs 11건 통과. .runtime/check-membership.cjs 390px Edge 모의 8개 게임 흐름 통과.
- 계약 갱신 PRD.md, GAME_RULES.md, API_SPEC.md, UI_SPEC.md, TEST_PLAN.md, DISCORD_STT.md. NOT_RUN 실제 Discord/Funnel, 60초 실시간 만료, GPU STT 재연결, 서버 음소거 소유권 복구, 운영 반영. 실행 중인 서버와 배포본 및 별도 Git 내보내기 폴더는 변경하지 않음. 다음 단계는 승인 후 재시작 및 동의한 실제 참가자 테스트.
- JOIN02 최종 로컬 PASS. 음성 재연결 중 준비·카운트다운 시간 보존, 음소거 복구 시 기존 모드 기준 적용. .runtime/python.exe -m ruff check backend, .runtime/python.exe -X utf8 -m pytest backend -q --tb=short 552건 통과. frontend npm.cmd run typecheck, npm.cmd run lint, npm.cmd run build -- --outDir ../.runtime/membership-dist --no-emptyOutDir 통과. TEST_DIST=.runtime/membership-dist 환경의 Playwright test --config .runtime/rejoin.config.cjs 2건 통과(Edge 재접속 및 360px 대기 신청·자동 합류·방장 명령).

## CLOUD01 · 2026-12-30 여러 채널 동시 운영과 원격 GPU
- A / T01, JOIN02 관련 로컬 PASS. backend/actor.py, playtest.py, test_game.py, test_directory.py. 서버·음성 채널 조합별 독립 방, 전체 10개 방, 빈 방 회수, 기존 전역 음성 슬롯 유지. 같은 서버 두 채널에서 일반 게임과 모의 음성 게임 동시 진행 및 잘못된 WS 접근 거절, 방 상한(축소 테스트) 확인.
- B / STT 동의 및 예산 로컬 PASS. backend/cloud.py, live.py, pipeline.py, directory.py, test_cloud.py, test_membership.py, poc/room_voice.cjs, .env.example. 공급자와 외부 동의가 확인된 경로에서만 보낸다. 기본 Windows LOCAL, 클라우드 호스트 미설정 시 음성 차단. 최근 UTC 32일 추정 예약 한도 최대 25시간. 실제 청구 한도는 공급자의 설정에 달려 있다. python -m pytest backend -q --tb=short 563건, ruff check backend deploy 및 변경 Python 파일 format --check PASS. node --test poc/*.test.cjs 11건, node --check poc/room_voice.cjs PASS.
- C / 화면 로컬 PASS. frontend/src.tsx, center.tsx, center.css, rejoin.spec.cjs. 별도 Modal 동의, 외부 전송과 음성 슬롯/한도 차단 안내. npm.cmd run typecheck, npm.cmd run lint, npm.cmd run build -- --outDir ../.runtime/cloud-dist --no-emptyOutDir PASS. Playwright .runtime/rejoin.config.cjs Edge 3건 및 node .runtime/check-cloud.cjs 390 모의 8종 PASS.
- D / 배포 준비 로컬 PASS. compose.yaml, .dockerignore, deploy/Dockerfile, modal_stt.py, modal-requirements.txt, check_worker.py, package_host.py, docs/CLOUD_HOSTING.md. 초기 Modal SDK 1.7.1 앱 로드 FAIL로 Web Function의 미지원 retries 인자 제거. 격리 SDK 재확인 및 check_worker.py 모의 요청 6건 PASS. ARM64용 pip install --dry-run (cp313)과 npm ci --dry-run --os=linux --cpu=arm64 두 패키지 PASS. python deploy/package_host.py로 .runtime/zasmine-cloud.zip 51개 파일 생성. 실제 .env, SQLite, node_modules 제외 및 압축 무결성·Compose YAML·추출본 모의 앱 생성 확인. PRD/GAME_RULES/ARCHITECTURE/API_SPEC/DISCORD_STT/UI_SPEC/TEST_PLAN/LOCAL_HOSTING 갱신.
- NOT_RUN Windows에 Docker 및 WSL Linux 배포판 없음. 실제 Linux 컨테이너, Oracle VM과 Tailscale 주소, Modal 인증·이미지 빌드·호출·콜드 스타트·과금 및 0원 지출 차단, 실 Discord 다중 채널과 DAVE·음소거 복구 미검증. 실서버 재시작, 공개, .env 수정, 계정 변경, Git 내보내기 변경 없음. 다음 단계는 사용자 계정에서 무료 자원과 예산 확인 후 승인된 별도 테스트 환경의 실측이다.
