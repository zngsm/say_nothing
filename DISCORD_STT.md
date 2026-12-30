# Discord, STT 및 음소거 복구

## 1. Phase 0 게이트 (미검증)
Discord 공식 voice 문서는 2026-03-01부터 E2EE 음성만 지원한다는 방침과 DAVE 기반 Opus frame 암호화를 명시한다. 실제 봇의 음성 수신/송신 지원은 별개 검증 대상. 접속만 성공했다고 음성 수신 성공으로 간주하지 않는다.
후보: discord.py + DAVE 대응 음성 수신 extension, 또는 별도 voice adapter. 이전 대화의 discord-ext-voice-recv-dave 등은 후보일 뿐 버전/안정성 미확정. 검증된 조합의 버전/commit 및 native deps(libopus 등)를 lockfile과 PoC 결과에 기록. Python 3.12 호환성도 검증. 필요 시 adapter를 Node 등으로 분리하되 프론트/도메인 계약 유지.
- 봇 음성 입장, DAVE 협상, 재키잉/멤버 입퇴장, 사용자별 Opus/PCM, 동시 발화 구분, 수신 중 효과음 송신, 재연결, 30분 지속 검증.
- 실패하면 원인/로그(민감정보 제외)/대안 기록. 운영 Discord 기능은 차단하고 게임 Mock으로 개발 가능하나 완료로 표시 금지.

## 2. 앱 등록/권한/인증
운영자 직접 Discord Developer Portal에서 application/bot 생성, OAuth2 redirect URI 등록, token/client secret 확보, 테스트 Guild 설치. bot 및 applications.commands scope로 설치, 웹 OAuth2는 identify. 필요한 채널 권한: View Channel, Connect, Speak, Mute Members(서바이벌), 메시지 게시 및 필요한 명령어 권한. Administrator 요구 금지. gateway voice states 이벤트 접근 필요; privileged intents는 실제 필요 여부 확인 후 최소화.
Slash 명령: /금칙어 시작(현재 채널 확인, 방 생성, 참여/설정 링크), 참여, 상태, 일시정지, 재개, 종료, 도움말. 방장만 게임 제어. 같은 guild 동시 voice 연결 1개를 MVP 제한. 명령어 등록과 링크는 테스트 서버부터.
인증: identify로 ID/프로필 조회, OAuth state 검증, server-side session; channel membership은 봇 voice state로 확인. 웹 사용자 OAuth와 봇 토큰은 분리. 동일 ID로 재접속. 웹 로그인은 음성 처리 동의와 별개.

## 3. 오디오 처리
동의한 roster + 채널 일치 + PLAYING + 생존/참여 상태에 해당하는 스트림만 처리. Discord bot/비참가자/동의 철회자 패킷은 STT 및 애플리케이션 버퍼 전에 필터. 음성 처리 사실은 Discord 채널에도 고지. 오디오 스트림의 사용자 매핑이 미확정이면 버림.
    RTP / transport / DAVE → 사용자별 Opus → PCM 48kHz
    → 16kHz mono PCM16 resample → 사용자별 VAD/buffer
    → STT provider → matcher → Room Actor → WS + effects/mute
입력 PCM 실제 포맷은 receiver API 확인 후 resample. 사용자별 독립 버퍼, VAD(초기 Silero/WebRTC 후보). 무음 500ms, 최대 chunk 4초, 최소 200ms, 경계 overlap 300ms (모두 초기 제안). 최종 발화와 chunk 결과만 사용; 중첩으로 중복 적발 방지. 음성 callback에서 STT 호출/무거운 처리 금지; 제한 queue에 넘기고 과부하면 pause. 버퍼는 라운드/버전/voice epoch 경계 분리.
AudioChunk: utterance_id, room_id, round_id, player_id, word_version, voice_epoch, pcm bytes, sample_rate, server capture start/end. Transcript: utterance_id, text, provider, latency_ms, optional token timing. 이력에는 적발 단어와 시각만, transcript는 비교 뒤 폐기.

## 4. Provider 계약
    class STTProvider(Protocol):
        async def transcribe(self, chunk: AudioChunk) -> Transcript: ...
        async def health_check(self) -> bool: ...
구현: Local(faster-whisper worker), Cloud(선정 API), Mock(테스트 전용). Router는 운영자 설정 STT_MODE:
- LOCAL: Local만, 장애 시 pause.
- CLOUD: Cloud만, 외부 처리 동의한 참가자만 시작 가능.
- AUTO: Local 우선, 장애/timeout/circuit open 시 Cloud 가능. 모든 활성 참가자의 외부 처리 동의 및 허용된 제공자 확인; 미동의 시 전환 대신 pause. 이중 인식 결과 동시 판정 금지.
- timeout, circuit breaker, bounded concurrency/queue, retry 최대 1회(구현 제안), 동일 utterance ID 유지. 지연 유예 초과 결과 폐기. 지속 장애/큐 적체는 자동 pause. 정상 복귀 시 health 확인 후 방장 재개.
- cloud 제공자 선택은 한국어 short utterance 성능, API 비용/최소 과금, 보관 정책/처리 지역을 검증 후 확정. 단가 미확정. 외부 서비스 무보관을 자동으로 보장하지 않는다.
- Local worker 후보: RTX 3060 Ti/32GB PC의 WSL2 CUDA, small vs large-v3-turbo, int8_float16 후보. 실제 동시 처리량, VRAM, latency 확인. CPU fallback은 별도 벤치마크.

## 5. 한국어 매칭
NFC+공백/구두점 정규화 → 후보 단어 → 형태소/허용 조사·어미/제외 합성어 판정. kiwipiepy 후보. 명사+조사 허용, 음절 일부 매치 금지. curated dictionary accepted_variants/excluded_variants.
| 단어 | 적발 | 통과 |
|---|---|---|
| 치킨 | 치킨을 먹자 | 치킨집 |
| 게임 | 게임이 좋아 | 게임기 |
| 진짜 | 진짜로? | 진작 |
| 근데 | 근데 말이야 | 유사 문자열 |
동음이의어 의미 분리는 MVP 비목표; 예: 사과(과일/사죄) 구별은 표기·형태만으로 보장 불가. 모호한 추천 단어는 제외. 사용자 직접 단어는 형태소 기준 적용. LLM 불필요. 정확도 기준 미달이면 모델/정책 수정, 오적발 이의 제기 제공.
보호 중 발화 제외, round/version 활성 interval 검증, 과거 버전 적발은 GAME_RULES 준수. 단어 변경과 STT 결과는 actor 직렬 처리.

## 6. 효과음
비음성 효과음(원본 제작/라이선스 확인), 시작 1초, 라운드 시작 0.5초, 적발 및 추리 성공 0.3초, 라운드 종료 0.8초, 게임 종료 1.5초(제안). SoundQueue 단일 재생, 500ms 내 반복 이벤트 coalesce, 과도한 backlog 삭제. 효과음 재생 중 수신 유지, bot stream 제외. 재생 실패는 게임 점수 rollback하지 않으며 경고 기록. TTS 금지.

## 7. 서버 음소거 및 복구 (필수)
서바이벌 적발 시 Discord member server mute=true (deafen 아님). REST permission 및 역할 계층/채널 상태 검증. 실제 API 성공 후 mute_status=applied; 실패는 pause하고 방장 안내. 서바이벌 시작 전 이미 서버 음소거된 사람은 준비 불가(스스로/관리자 해결 후 참여). 점수 모드는 서버 mute 호출 금지.
SQLite persistent ledger:
    mute_operations(operation_id PK, guild_id, user_id, voice_channel_id,
      game_id, prior_mute, state, created_at_ms, updated_at_ms, error_code)
state: PENDING_APPLY → APPLIED → PENDING_RESTORE → RESTORED; 실패/모호성은 RESTORE_REQUIRED. Discord REST 호출 전 journal commit; 성공 후 상태 확정. API와 DB 원자 커밋 불가능하므로 재시작 시 PENDING_APPLY도 조회/조정. bot이 적용한 것으로 확인된 상태만 복구.
- 음소거 적용 전 기존 상태 기록. 이미 mute된 사용자는 bot 소유 아님. 탈락-복구-재탈락은 개별 operation으로 추적.
- 다음 라운드 전, 이의 승인, 명시 퇴장/철회, 강제 종료/정상 종료, startup reconciliation에서 복구 시도. bot 연결 유지 실패 시 HTTP로 복구 가능한지 검사.
- 복구 전 Discord 현재 상태 재조회. 외부 moderator 변경/원래 상태/ownership이 불명확하면 임의 unmute 금지; 운영자에게 수동 확인 알림. Discord mute는 boolean이라 소유권을 완벽히 추적 못함. 관리자가 동시에 변경하는 race를 PoC에서 검증하고 본 제약 안내.
- channel 이탈 등 API 적용 불가 시 RESTORE_REQUIRED 유지, 재입장 및 startup에서 재시도. 지수 backoff/rate limit 대응. 모든 대상 복구 확인 전 다음 라운드/재경기 시작 금지. 강제 종료 후에도 outstanding ledger 유지.
- 종료 시 최대한 복구 시도 후 봇 퇴장. 운영자 복구 도구는 ledger의 특정 게임/사용자만 조회/복구하고 audit 남김. 전체 서버 일괄 unmute 금지. 장애 복구 정보는 성공 확인 후 제한 TTL로 정리.
- 프로세스 완전 종료 중 즉시 복구 보장은 불가능. 재기동 및 관리자 수동 복구 절차 안내.

## 8. 개인정보
원본 오디오는 메모리 일시 처리만. 파일 기록/전체 STT 로그/저장 금지. 외부 전송 동의 별도, 미동의자 데이터 보내지 않음. 철회 시 신규 수신/전송 차단, 버퍼/큐 취소, 이미 외부로 전송된 데이터는 제공자 정책상 회수 보장 불가. 결과는 메모리 최대 24h; 음소거 ledger 최소 ID 및 상태만 영속. 디버그 로그도 비밀 단어/음성/문장/토큰 제외.

## 9. 참고 (공식 문서 확인 2026-12-23; 실제 프로젝트 테스트 아님)
- Discord Voice Connections: https://docs.discord.com/developers/topics/voice-connections
- DAVE Protocol: https://github.com/discord/dave-protocol
- Discord OAuth2: https://docs.discord.com/developers/topics/oauth2
- Discord Gateway: https://docs.discord.com/developers/events/gateway
- Discord Guild resource (권한 및 member 수정 계약 검증 시 참고): https://docs.discord.com/developers/resources/guild
- Discord Bot setup: https://docs.discord.com/developers/quick-start/getting-started


## 2026-12-29 Q17 공통 질문 선공개 및 합성어 판정 (이전 규칙 대체)

한국어 STT 결과를 NFC로 정규화하고 한글 2~10자 금칙어의 연속 문자열 포함 여부를 판정한다. ‘게임’은 엔드게임·보드게임·게임기, ‘중국’은 중국사람도 포함한다. 공백을 건너뛰지 않는다. 내기에서 겹치는 구간은 긴 단어 우선, 길이가 같으면 앞쪽 우선이며 독립적으로 반복된 구간은 각각 센다. 추리 입력과 말버릇 학습에는 이 규칙을 적용하지 않는다.


## HUB19 2026-12-30 발음 게임
발음 게임은 기존 Discord DAVE 로컬 음성 경로와 단일 음성 게임 제한을 사용한다. 현재 차례에만 해당 좌석에 0이 아닌 턴 번호를 전송한다. 이전 턴과 다른 사람의 결과는 무시한다. 인식 결과를 NFC로 정규화하고 공백·구두점을 제거한 뒤 카드별 허용 표기(예 원리/월리, 논리/놀리, 신라/실라) 중 일치하는 경로의 진행 위치만 유지한다. 카드 간 짧게 끊어 읽는 것을 권장한다. 개인화 관찰 제외. STT가 교정한 발음과 실제 음소를 구별할 수 없는 한계가 있다.


## HUB20 2026-12-30 발음 게임 판정
발음 게임에서 카드의 허용 표기와 ㅐ·ㅔ 차이를 인정한다. 표기에서 벗어난 반복, 다른 발음 또는 순서, 미완독은 실패다. 읽기 시작 후 인식된 두 음성 구간 사이에 카드 내부 1.5초, 카드 사이 3초 이상 공백이 있으면 실패로 판정한다. 전체 미인식 시 기존처럼 재시도한다. 시간 기준은 실사용 조정 전 초기값이다. 발음 게임 전용 config.reading=true일 때만 좌석 PCM 헤더 19바이트 뒤에 첫 유성 프레임 시각을 little-endian double 밀리초 8바이트로 추가한다. 800ms 무음 분할, 연속 조각 간 중복 문맥 제외. STT가 제거한 반복은 놓칠 수 있고 전송 손실은 공백으로 보일 수 있다.


## JOIN02 · 중간 참여와 이탈 (2026-12-30)
명단 변경 시 기존 수신을 중단하고 정리 및 음소거 복구를 기다린다. 채널과 동의를 재확인하고 새 명단으로 음성 수신기를 연다. 금칙어 대화는 일시정지하고 재연결 뒤 생존 모드 탈락자에게만 음소거를 다시 요청한다. 수신기가 먼저 끊어져도 채널을 재검사한다. 반복 장애는 자동 재시도를 제한한다.


## CLOUD01 · 채널별 게임방과 선택형 원격 STT (2026-12-30)
Windows 로컬 수신·인식은 기존대로 유지한다. 원격 인식은 별도 동의 후 Modal 프록시 인증으로만 호출한다. POST 본문은 16 kHz mono PCM16 6400~128000 짝수 바이트로 제한한다. 빈 요청은 모델 준비용이다. HTTP 리디렉션과 임의 공급자를 허용하지 않는다. Discord 계정·게임 정보는 보내지 않는다. 음성 처리 중 한도 초과 및 공급자 오류 시 추가 전송을 차단한다. 복구 시 기존 음소거 원장과 모더레이터 보호 규칙을 유지한다.
