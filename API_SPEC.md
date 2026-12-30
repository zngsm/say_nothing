# REST / WebSocket 계약 v2.0
본 문서는 구현 제안 계약이다. 변경은 FE/BE 타입 및 테스트 동시 수정. JSON UTF-8, Discord Snowflake는 문자열. 서버 시각은 UTC epoch milliseconds 정수. API 오류: {"error":{"code":"INVALID_PHASE","message":"현재 단계에서 사용할 수 없습니다."}}. 민감한 입력/단어를 에러에 echo하지 않는다.

## 인증 및 접근
Discord OAuth2 Authorization Code + identify. 서버 교환, state single use, HTTPS redirect URI 고정, 사용 가능 시 PKCE. HttpOnly Secure SameSite=Lax session cookie; REST mutation CSRF 토큰/Origin 검사, WS handshake Origin 및 세션 검증. OAuth access token은 프로필 조회 후 필요 없으면 폐기. 인증된 세션의 Discord ID에서 actor 결정; body player_id 신뢰 금지. 게임 방 membership/채널/host 권한은 서버 확인. 동의 철회 API 및 session logout. 미인증 401, 권한 403, 존재하지 않음 404, phase/conflict 409, validation 422, rate limiting 429, provider unavailable 503.

## REST
| Method | Endpoint | 요청 및 결과 |
|---|---|---|
| GET | /auth/discord/login | return_to는 허용된 내부 경로; redirect |
| GET | /auth/discord/callback | code/state; session 발급 및 redirect |
| POST | /auth/logout | session revoke; WS 종료 |
| GET | /api/me | {id,display_name,avatar_url,csrf_token} |
| POST | /api/rooms | {guild_id,voice_channel_id}; voice state 확인 및 host=actor, room_id/code/link |
| GET | /api/rooms/:id | viewer-specific snapshot |
| POST | /api/rooms/:id/join | {consent_local:true,consent_cloud:false}; 참가 및 snapshot |
| POST | /api/rooms/:id/leave | 명시 퇴장, 복구 정책 실행 |
| POST | /api/rooms/:id/consent | {consent_local,consent_cloud}; 변경/철회 |
| PATCH | /api/rooms/:id/settings | {mode,total_rounds,round_seconds}; host WAITING 한정 |
| GET | /api/rooms/:id/word-suggestion | 자신의 지정 대상용 정적 추천, ROUND_PREPARING 한정 |
| GET | /api/rooms/:id/question-suggestion | host ROUND_PREPARING 한정 |
| GET | /api/games/:id/result | 참가자 전용 최종 result, TTL |
| WS | /ws/rooms/:id | 인증된 방 참가자 전용 |
Discord 명령어로 방 생성할 때도 동일 application service 사용. REST create는 서버가 실제 음성 채널 및 봇 설치/권한 검증; 초대 코드 자체는 인증 수단이 아니다. 추천 요청은 현재 자기 금칙어를 필터 조건에 넣어 추론되는 oracle을 만들지 않는다. 사용자별 요청 제한(초기 5/s, burst 10; 구현 제안).

## Client WS commands
예:
    {"type":"word.submit","command_id":"uuid","game_id":"g1","round_id":"r1","payload":{"word":"진짜","confirmed":true}}
모든 mutation command 고유 ID; round-scoped 명령은 round_id 필수. 중복 ID는 기존 ack 재전송, 상태 재변경 없음.
| type | payload | 권한/상태 |
|---|---|---|
| player.ready | {ready} | 본인 WAITING |
| game.start | {} | host WAITING, 조건 검증 |
| word.submit | {word,confirmed} | ROUND_PREPARING, 서버가 target 계산 |
| question.submit | {text,confirmed} | host ROUND_PREPARING, 빈 확정 auto |
| word.guess | {guess,expected_word_version} | PLAYING 생존자 |
| game.pause | {} | host PLAYING |
| game.resume | {} | host PAUSED, health OK |
| game.stop | {} | host, 활성 game |
| violation.appeal | {violation_id} | 해당 player, 활성 라운드 |
| violation.resolve | {violation_id,approved} | 판정 권한자, 정산 전 |
| game.rematch | {} | host FINISHED, mute cleanup OK |
| room.sync | {last_sequence} | 참가자 |
| ping | {client_time_ms} | 참가자 |
음성 recognized/적발/score/mute 명령은 클라이언트 허용하지 않는다.
Ack: {"type":"command.ack","command_id":"uuid","ok":true,"sequence":41}. 실패는 ok:false, error:{code,message}. ack/개인 오류는 room sequence와 별도; 점수 성공 표시는 snapshot/event 기준.

## Server messages
    {"type":"violation.detected","event_id":"e9","sequence":42,"room_id":"rm1","game_id":"g1","round_id":"r1","server_time_ms":1798000000000,"payload":{"player_id":"111","violation_id":"v1","previous_word":"근데","penalty":10,"score":90,"alive":true,"word_version":3}}
sequence는 room mutation commit마다 단조 증가. 구독자별 필터링으로 private 이벤트 누락이 gap처럼 보이지 않도록 각 sequence마다 viewer-specific batch 또는 빈 batch 전송(구현 제안). 한 commit의 복수 이벤트는 events 배열 단일 메시지로 전달:
    {"type":"room.events","sequence":42,"room_id":"rm1","game_id":"g1","round_id":"r1","server_time_ms":1798000000000,"events":[{"type":"score.updated","event_id":"e9","payload":{"player_id":"111","score":90,"delta":-10}}]}
위 단일 event 예시는 내부 모델이며 wire는 room.events를 사용.
| event | payload 핵심 |
|---|---|
| room.snapshot | 아래 snapshot 전체(독립 메시지) |
| player.updated | 공개 player projection |
| game.started | game_id, settings, roster |
| round.preparing | round_id, ordinal, order_ids, deadline_ms, own_target_id |
| preparation.updated | player_id/ready, question_confirmed (초안은 본인 별도) |
| round.countdown | deadline_ms, question, viewer별 assignments |
| round.started | deadline_ms, round_id |
| word.assigned | player_id, version, protected_until_ms, word(타인만) |
| violation.detected | player_id, violation_id, previous_word, penalty, score, alive, version, occurred_at_ms |
| guess.result | 사적인 command_id, correct, attempts_left, cooldown_until_ms; 타인에게는 성공 알림만 |
| score.updated | player_id, delta, score, reason |
| violation.resolved | violation_id, status, score_delta, alive |
| player.voice_updated | player_id, connected, speaking, mute_status |
| stt.status_changed | healthy/degraded/unavailable, provider mode(비밀 제외) |
| game.paused | reason_code, remaining_ms |
| game.resumed | deadline_ms |
| round.settling | deadline_ms |
| round.finished | 모든 종료 단어/통계/점수, result_deadline_ms |
| game.finished | 최종 순위, 상, cleanup_status |
| error | code,message (요청별 private) |
| pong | client_time_ms, server_time_ms |

## Snapshot 예시 (플레이어 111의 관점)
    {
      "type":"room.snapshot","sequence":43,"server_time_ms":1798000001000,
      "room_id":"rm1","game_id":"g1","host_id":"111","phase":"PLAYING",
      "settings":{"mode":"score","total_rounds":5,"round_seconds":180},
      "me":{"id":"111","attempts_left":2,"guess_cooldown_until_ms":1798000002000,"word_version":3},
      "round":{"id":"r1","ordinal":1,"deadline_ms":1798000090000,"question":"최근 후회한 소비는?","order_ids":["111","222","333"]},
      "players":[
        {"id":"111","name":"나","score":90,"alive":true,"word_version":3,"connected":true,"mute_status":"none"},
        {"id":"222","name":"감자","score":100,"alive":true,"word":"진짜","word_version":1,"connected":true,"mute_status":"none"},
        {"id":"333","name":"해리","score":100,"alive":true,"word":"근데","word_version":1,"connected":true,"mute_status":"none"}
      ],
      "stt":{"status":"healthy"}
    }
PREPARING에는 own_target_id, own draft/confirmed, prep_deadline, public readiness. 방장에게 own question draft만 추가. 카운트다운부터 질문/타인 단어 공개. 이전 버전 이력은 종료된 버전만 공개. 자기 활성 단어는 null이나 숨은 CSS가 아니라 key 자체를 제외하며 길이/해시/후보/전체 transcript도 보내지 않는다. round.result 내 종료 단어는 공개 가능. 개인 추리 입력/오답을 타인에게 전송 금지.

## 재접속 및 경쟁
snapshot과 이후 batch의 sequence를 서버에서 일관되게 캡처. gap/새 game_id 시 sync, 이전 sequence 무시. exponential backoff + jitter. heartbeat 20초(제안), 60초 미응답 종료. WS는 로그아웃/회원 권한 변경 시 revoke. countdown/remaining 계산은 서버 clock offset 표시 전용으로 사용.
대표 오류: UNAUTHORIZED, WRONG_VOICE_CHANNEL, CONSENT_REQUIRED, ROOM_FULL, GUILD_GAME_EXISTS, NOT_HOST, INVALID_PHASE, STALE_ROUND, STALE_WORD_VERSION, INVALID_INPUT, NO_GUESSES, COOLDOWN, PLAYER_ELIMINATED, STT_UNAVAILABLE, MUTE_FAILED, RATE_LIMITED, INTERNAL_ERROR.

## 로컬 DEMO 전용 계약
127.0.0.1:8765, development 및 ENABLE_MOCK=true 한정. POST /demo/session/{seat} (문자열 1~3) → {room}, HttpOnly demo 쿠키. 실제 인증 및 음성 없음. WS /ws/rooms/{room}에서 전체 room.snapshot 반복 송신. game_id와 round_id(대기 중 null) 및 command_id 필수. game.settings payload는 REST 설정과 동일. demo.word / demo.question은 {type,value} 추천 응답. snapshot은 room_id, sequence, game_id, round_id, host_id, phase, ordinal, remaining(초), settings, question, players[{id,score,ready,alive,word?}], me{id,target?,draft?,question?,confirmed?,version?,attempts?,cooldown?}, hits(키별 player,word,status), history(라운드별 ID별 words,score,hits,seconds). 오류는 일반 메시지로만 반환. 운영 계약과 격리.
DEMO snapshot.ranks는 FINISHED에서 ID별 공동 등수, 그 외 빈 객체다.

## Discord 웹 테스트 전용
backend.playtest는 설정된 단일 서버 및 채널에서 음성 처리 없이 UI를 검증한다. /demo/* 미제공. POST /api/playtest/join (빈 본문, Origin 및 X-CSRF-Token 필수) → {room}. 최초 입장자가 방장이다. POST /api/playtest/leave (동일 인증, WAITING) → {ok:true}. 채널 재확인 실패 시 403 또는 503, 정원 초과 또는 진행 중 신규 입장 시 409. 웹 입장은 음성 처리 동의가 아니다.
WSS /ws/rooms/{room} 은 OAuth 세션, Origin, 방 멤버십을 요구한다. 테스트 스냅샷은 DEMO 전체 스냅샷 계약에 players[].name, connected를 추가한다. 추천 요청은 word.suggest와 question.suggest, 응답은 {type,value}. 양 테스트에서 delegate는 방장 이의 판정자 ID 또는 null, me.last_correct는 직전 추리 결과 또는 null, history 내 사용자별 correct,delta,survived,participated가 추가된다. 음성 미연결 상태에서는 참여 보상이 발생하지 않는다.
POST /api/playtest/{rid}/new/{game_id}는 Origin 및 X-CSRF-Token 필수. 현재 방의 방장만 FINISHED 및 복구 대기 없음, 현재 채널 일치 조건에서 새 방을 생성한다. 응답 {room}. 이전 소켓 종료 코드는 4001. 방장만 남고 나머지는 새 방에 직접 입장한다. 이전 요청 재사용 409, 비방장 403.

## 점수 경쟁 음성 실험 (이전 웹 테스트 범위 갱신)
backend.playtest:build의 score는 참가자 전원 개별 동의 후에만 시작한다. survival은 음성 없는 UI 확인용이다. voice.consent는 기존 WS 명령 봉투와 payload {consent_local:boolean}을 사용하며 개인 동의 상태를 설정한다. 성공은 다음 snapshot으로 확인. 대기실 또는 일시정지에서 동의, 언제든 철회. 설정 변경, 게임 종료 및 재경기에서 초기화. players[].consent_local, snapshot.voice(disabled|idle|connecting|ready|listening|failed) 제공. Discord 수신 및 GPU 처리 실패 시 시작 차단 또는 정지. 외부 STT 전송과 실제 음소거 없음.
T23 음성 진단. countdown부터 정산까지 me.processed_chunks는 본인 판정에 들어온 이번 라운드 음성 구간 수, me.recognized_chunks는 공백 외 인식 결과가 있는 구간 수. 정수이며 본인에게만 제공. 정확도나 적발 횟수가 아니다.

## 2026-12-25 서바이벌 음성 테스트 계약
기존 점수 전용 제한을 대체한다. 인증된 웹 테스트의 voice.consent 명령에는 game_id, command_id, payload.consent_local이 필요하다. 서바이벌 동의는 추가로 consent_mute=true, 점수 모드에서는 false 또는 생략. 철회는 consent_local=false로 요청한다. 설정 변경 시 전원 재동의한다. 중복 ID는 기존 ack를 사용한다.
스냅샷은 cleanup(clear/restoring/manual), warning(안내문), players[].mute_status(none/pending/applied/manual), me.quiet(30초 이상 발화 미집계 여부)를 추가한다. 기존 voice 상태가 두 모드에 적용된다. 실제 음성 처리는 PLAYING에서만 시작한다. 내부 Python과 Node 사이에서만 처리하는 19바이트 헤더에서 seat 255는 음소거 작업 확인, 254는 효과음 재생 경고다. 브라우저에서 음소거 명령은 받지 않는다.

### 2026-12-27 웹 테스트 계약 변경 (기존 동의 초기화 규칙 대체)
- voice.consent에 선택 필드 ready:boolean 추가. 대기실에서 consent_local=true와 ready=true를 함께 보내면 동의와 준비를 한 번에 적용한다. 서바이벌은 consent_mute=true 필수. 철회하면 준비도 해제한다.
- 같은 방과 모드에서 시간·라운드 설정 변경, 게임 종료, 재경기, 웹 재접속 시 동의를 유지한다. 재경기 시 준비는 초기화한다. 모드를 변경하면 전원 동의와 준비를 초기화한다. 방 교체, 퇴장, 음성 채널 이탈 확인, 철회, 서버 재시작 시 동의를 유지하지 않는다.
- word.submit의 기존 필드에 auto:boolean 및 방장 전용 question:string(최대 200자)을 선택적으로 추가한다. auto=true, confirmed=true, word 생략 또는 빈 문자열이면 잠금 시 최종 질문 기준으로 자동 지정한다. 이때 ready=true, me.draft는 빈 문자열이다. question을 함께 보내면 같은 명령에서 질문도 확정한다. 질문이 비면 잠금 시 자동 선택한다. 기존 개별 확정도 지원한다.

### 2026-12-27 개인화 및 준비 명령
- 인증된 음성 테스트 서버에서 habit.preference 명령은 기존 game_id, round_id, command_id 봉투와 payload.enabled(boolean)를 사용한다. 대기실에서 본인만 활성화 가능하며 언제든 비활성화하면 본인 통계를 삭제한다. 서버와 계정은 인증 컨텍스트에서 결정한다. 성공 시 다음 snapshot.me.personalized(boolean)로 확인한다. 다른 참가자 설정과 통계, 후보 출처는 직렬화하지 않는다. 음성 동의와 별개다.
- word.suggest 및 demo.word 요청의 선택 필드 payload.question은 방장만 보낼 수 있는 최대 200자 미리보기다. 저장된 질문을 바꾸지 않는다. 응답은 기존 value만 사용한다.
- word.submit의 confirmed=false는 초안 저장 또는 준비 취소다. auto=true 및 빈 단어, 방장 question을 함께 사용할 수 있다. confirmed=true에서만 준비되며 전원 준비 시 잠근다.
인증된 웹 방의 room.snapshot.players[].avatar_url은 /api/me.avatar_url과 동일한 Discord 계정의 CDN PNG 주소다. 사진이 없으면 Discord 기본 아바타를 사용한다. 데모는 생략 가능하다.
2026-12-27 서버별 프로필 우선으로 변경. /api/me.display_name 및 players[].name은 로그인 시 지정된 Discord 서버의 nick → global_name → username 순서로 결정한다. avatar_url은 서버 전용 사진 → 계정 사진 → Discord 기본 사진 순서다. 기존 필드와 identify 권한 범위 유지.

### 자동 채널 모드
로그인 시 Gateway로 확인한 서버·음성 채널을 Discord REST로 재검증해 세션 내부에 결합한다. 클라이언트가 제출한 위치는 사용하지 않는다. /api/me 및 WS 필드는 변경하지 않는다. 위치가 없거나 모호한 로그인 또는 이동 후 입장은 403, 같은 서버의 다른 채널은 독립된 방을 사용한다. 다른 채널의 방 ID로는 WS를 구독하지 못한다. 음성 처리 슬롯이 없을 때 게임 시작을 거절하고 snapshot.warning으로 알린다.

### 방장 이양
WS game.transfer_host 명령은 기존 command_id, game_id, round_id와 payload {"player_id":"대상 Discord ID"}를 사용한다. WAITING, PLAYING, PAUSED, FINISHED에서 현재 방장이 동일 방의 다른 참가자에게만 이양한다. 실제 서버는 두 사람의 음성 채널을 재검사한다. 음성 연결 중에는 거부한다. 성공 시 기존 command.ack과 room.snapshot의 host_id, delegate로 반영한다. delegate는 참가 순서상 방장을 제외한 첫 사람이다. 재경기 시 방장을 유지한다.

## 내기 모드 계약
game.settings의 mode에 bet 추가. total_rounds와 round_seconds는 기존 schema를 유지하고 bet에서는 진행에 사용하지 않는다. 음성 동의는 consent_local=true, consent_mute=false. 방장 전용 game.next_round의 payload.action은 replace 또는 accumulate이며 PLAYING에서만 허용한다. 기존 game.stop은 현재 라운드까지 합산한다. PLAYING 중 두 명령 모두 ROUND_SETTLING을 거쳐 각각 ROUND_PREPARING 또는 FINISHED로 간다.
room.snapshot은 PLAYING의 remaining=0을 무제한으로 해석한다. 내기 score는 종료 전 0, 종료 후 100 − hits − silence_penalty로 계산한 총점(음수 허용)이며 큰 값부터 공동 순위를 매긴다. 종료 시 players[]에 hits, silence_penalty, eligible_seconds, seconds를 제공한다. 진행 중 me.input_muted는 본인 Discord 음소거 상태다. 준비 중 me.carried는 지정 대상의 유지 단어 배열이다. 본인 외 players[].word는 누적 단어를 가운데점으로 구분한다. 내기 hits는 빈 객체다. 종료 전 history는 비어 있고 종료 시 history[라운드][사용자ID].counts에 단어별 횟수를 제공한다. 없는 키는 0회로 간주한다.

## 게임센터
POST /api/playtest/join?game=say|liar|pick|balance|teams|ladder|wheel|quiz. 미지정 시 say. 최초 방 생성만 선택을 적용하며 기존 방은 입장·복귀만 허용한다. OAuth, origin, CSRF, Discord 채널 확인은 유지한다.
WS game.select {kind}는 WAITING 또는 FINISHED 방장만 실행하며 새 game_id 발행. party.start {teams?, labels?}는 방장만 실행한다. PARTY에서 party.vote {value}는 참가자 ID 또는 밸런스 문자열 0/1, party.answer {value}는 1~50자 문자열을 받는다. game_id, round_id, command_id 검증은 기존과 같다. 퀴즈는 문제마다 round_id 변경. game.stop, game.rematch, game.transfer_host 사용 가능.
신규 게임 snapshot에 party {kind,voted,votes} 추가. 게임에 따라 topic, role, word, options, counts, liar, caught, teams, steps, bottom, labels, winner, cancelled, prompt, number, picture, missed, answer, solved가 선택적으로 포함된다. 투표 중 다른 사람의 선택, 라이어에게 제시어, 정답 공개 전 퀴즈 정답은 보내지 않는다. 팀과 추첨 결과는 서버가 생성한다.
로컬 데모 전용 WS /demo/solo/{kind}/{count}는 Origin, loopback, 개발 플래그 검사 후 연결마다 별도 Actor를 만든다. count는 본인 포함 2~10명. 일반 게임 명령과 demo.hit {player_id}를 지원한다. 실서비스에는 마운트하지 않는다.


## 2026-12-29 HUB05~07 변경 사항 (이전 내용보다 우선)

party.start에 지목·밸런스 rounds(5/10/15/20), 라이어 variant(classic/blind)와 category(랜덤 또는 주제)를 전달한다. PARTY에서 전원 투표 후 방장만 party.next 가능. party.public의 number, total, topic과 밸런스 options를 표시하고 집계 후 counts를 제공한다. 최종 party.results에는 완료 질문만 포함한다. blind 진행 중 개인에게 자기 단어만 전달하고 역할과 odd_word는 결과 전 공개하지 않는다.


## 2026-12-29 Q17 공통 질문 선공개 및 합성어 판정 (이전 규칙 대체)

ROUND_PREPARING에서 내기 외에는 question이 비어 있고 remaining이 0이면 시간 무제한 주제 상의 단계다. question.submit은 방장만 허용하며 text와 confirmed를 받는다. 미공개 초안은 방장 me.question으로만 제공한다. confirmed=true이면 질문을 고정하고 모든 참가자에게 최상위 question을 전송하며 remaining은 60부터 감소한다. 이후 질문 수정은 거절한다. 배정 단계에서만 word.suggest, word.submit이 가능하다. question 필드를 같이 보내는 기존 단일 제출은 거절한다. 참가자 추천은 공개한 질문을 사용한다. 내기는 question이 비어 있어도 바로 배정 가능하다.


## HUB18 2026-12-29 라이어 최종 추리 (기존 투표 즉시 종료 규칙 변경)
라이어 지목 성공 시 PARTY 유지, round_id 갱신, party.guessing=true, liar와 counts 공개. word 및 odd_word 미전송. 라이어만 party.answer {value}로 1~50자 1회 제출한다. NFC·공백·대소문자 정규화 비교. FINISHED의 caught는 투표 적발 여부, guess_result는 correct/wrong/timeout/escaped다.


## HUB19 2026-12-30 발음 게임
game.select kind=pronounce. voice.consent consent_local=true ready=true 이후 game.start 사용. party.start 금지. PARTY에서 party.draw 빈 payload로 현재 차례만 뽑기 또는 재시도. 게임 및 턴 식별자 검증. party.stage=waiting/draw/read/retry/done, reader, cards, side=left/right/null, progress, last={player,passed,length} 또는 null. players.score는 벌점의 음수다. 방장 game.stop 및 game.rematch 지원. demo.read {passed}는 로컬 Solo 전용. 공개 서버에서는 텍스트나 클라이언트 판정을 받지 않는다.


## HUB20 2026-12-30 발음 게임 판정
발음 게임 실패 시 last.card는 1부터 시작하는 카드 번호이며 last.reason은 repeat, pause, mismatch, incomplete 중 하나다. 성공에는 두 필드가 없다.


## HUB21 2026-12-30 발음 카드 자유 배치 (기존 방향 강제 규칙 대체)
발음 게임 party.draw 뒤 기존 카드가 있으면 stage=place, pending=새 카드, side=추천 방향. party.place {position}은 현재 차례인 사람만 호출. 0~기존 카드 수 범위의 정수로 삽입 위치를 정한다. 배치 후 stage=read, position은 새 카드 인덱스, side는 left/right/middle. 첫 장은 위치 0, side=null. 재시도에는 재배치 불가.


## REJOIN01 2026-12-30 접속 복구
POST /api/playtest/join?resume=1은 기존 참가자 복귀 전용이다. 로그인, Origin, CSRF, 현재 음성 채널과 기존 자리 확인 후 기존 room만 반환한다. 새 방·자리 생성 금지. 409 detail은 room_missing, seat_missing, room_limit, room_full, room_finished, game_started를 구분하며 채널 불일치는 403 wrong_channel이다.


## JOIN02 · 중간 참여와 이탈 (2026-12-30)
기존 인증·Origin·CSRF·Discord 채널 검증을 유지한다. POST /api/playtest/join 응답 중 409 game_started 및 room_finished는 offer{game,kind,title,mode,active,count,number,total,full,queued}를 포함할 수 있다. number와 total은 null 가능하다. POST 같은 경로에 queue=<game_id>를 지정해 대기한다. 진행 중 음성 게임은 consent=<mode>가 필수이며 survival은 서버 음소거 동의를 포함한다. 동의 누락은 403 consent_required, 내보내기는 409 removed다. 대기 중에는 3초마다 resume=1로 상태만 확인한다. 대기 등록도 기존 자리로 인정하되 합류 전에는 room ID와 WS 접근을 주지 않는다. POST /api/playtest/leave는 전 단계 즉시 퇴장 또는 대기 취소다.
room.snapshot에 queue[{id,name,approved}], rebuilding:boolean, players[].grace(초), departed[id]{name,score?,hits?,seconds?,eligible_seconds?,silence_penalty?}, previous_scores[id]{name,score,...}, 추첨 party.draw_ids[] 추가. 내기 진행 중 departed는 이름만 제공한다. history 각 회차에는 해당 시점에 참여한 사용자만 있다. WS roster.approve 및 roster.kick은 기존 명령 봉투와 payload.player_id를 쓰고 현재 방장만 실행한다. game.transfer_host는 진행 중 전체 단계에 허용한다.


## CLOUD01 · 채널별 게임방과 선택형 원격 STT (2026-12-30)
인증된 자동 채널의 POST /api/playtest/join은 활성 방 10개가 모두 차 있으면 새 방만 409 room_limit으로 거절한다. 빈 방은 회수할 수 있다. room.snapshot에 cloud(boolean), voice_busy(boolean), voice_block(차단 사유 또는 빈 문자열)을 제공한다. cloud=true이면 voice.consent의 consent_local=true에 더해 consent_cloud=true가 필요하다. 서바이벌은 기존 consent_mute=true도 필요하다. 409 응답의 offer.cloud=true이면서 진행 중인 음성 게임이면 대기 등록 시 기존 consent와 별도로 cloud=1이 필수다. 거절 시 403 consent_required. 공급자 주소, 자격 증명, 타 방 정보, 사용 예산은 전송하지 않는다.
