# 테스트 계획 v2.0

## 1. 전략
실제 Discord 연동에 앞서 adapter fakes, FakeClock, seeded RNG, Mock STT로 도메인 테스트. pytest unit/integration, Vitest 및 Playwright, 마지막 실제 Discord 테스트. Mock 결과와 실제 검증 결과 구별. 실 사용자 음성 저장 없이 동의한 테스트 세션의 익명 aggregate만 기록. 미검증은 NOT_RUN, 실패는 FAIL, 증거 있는 경우만 PASS.

## 2. 필수 케이스
| ID | 케이스 | 기대 결과 |
|---|---|---|
| T01 | 2명/11명 또는 미동의/다른 채널 시작 | 서버 거절 |
| T02 | 3/6/10명 셔플, 여러 seed | 순열, 모든 indegree/outdegree 1, 자기 지정 없음 |
| T03 | 입력/추천/재추천/수정 | 자기 지정 대상만 수정, 기존 초안 갱신 |
| T04 | 중복 단어/미입력/준비 타임아웃 | 서버 자동 충돌 해결/추천, 비밀 노출 없음 |
| T05 | 방장 질문 직접/추천/빈칸/타임아웃 | 카운트다운부터 동일 질문 공개, 비방장 수정 불가 |
| T06 | 동시 확정/타임아웃 | ROUND_PREPARING 종료 단 한 번 |
| T07 | 서바이벌 first hit | OUT 1회/mute 명령 1회, 듣기 가능, 추리 불가 |
| T08 | 서바이벌 최후 1인/0인/시간 종료 | 유예 처리 후 생존+참여 조건 점수, 탈락 0 |
| T09 | 다음 라운드 및 종료 | 복구 성공 전 시작 금지, 전원 부활, 새 순서 |
| T10 | 점수 모드 연속 적발 | 매 유효 버전 -10, 자동 다른 단어, 음소거 호출 0 |
| T11 | 두 모드 추리 정상/오답 | 서바이벌 +0, 점수 +5, 정답만 교체; 오답 무감점 |
| T12 | 추리권/쿨타임/중복 command | 라운드 3회, 5초 간격, 교체 시 권 유지, 중복 미소모 |
| T13 | 보호 시간/동일 발화 반복/overlap | 3초 보호 및 중복 감점 방지 |
| T14 | 늦은 STT vs 추리 성공 | 과거 유효 발화 감점/탈락, 현재 교체 불필요 |
| T15 | 마감 전/후 발화 및 유예 | 전자 유예 내만 집계, 후자 폐기 |
| T16 | 점수 음수/동점/생존 보너스/무적발 보너스 | 규칙과 일치, 정산 중복 없음 |
| T17 | 침묵/VAD 중첩/조기 종료 | 조건 충족자만 종료 보상, 침묵 경고 |
| T18 | 이의 승인/거절/중복 승인 | 역분개 1회, 서바이벌 복구, 통계 정확 |
| T19 | 웹 종료/재접속/이벤트 누락 | 게임 지속, viewer snapshot 복원 |
| T20 | 모든 REST/WS/generic error/추천 검사 | 본인 활성 단어, 길이/후보/해시 비노출(방장 포함) |
| T21 | 권한 없는 설정/추리/적발/다른 방 접근 | 거절, 상태 불변 |
| T22 | OAuth state 재사용/CSRF/WS origin/만료 | 거절, 토큰 로깅 없음 |
| T23 | 한국어 조사/합성어/유사 발음 | curated test fixture와 일치 |
| T24 | LOCAL/CLOUD/AUTO, 타임아웃/미동의 | 외부 미동의 전송 0, 장애 pause |
| T25 | 동의 철회 및 미참가자 | 버퍼/대기 작업 폐기, STT 전달 0 |
| T26 | 봇 자기 음성/효과음 중 수신 | bot stream 제외, 다른 참가자 정상 인식 |
| T27 | mute 기존 상태/권한 실패 | 기존 mute 보존, 실패 pause 및 안내 |
| T28 | crash 전후 PENDING/APPLIED/RESTORE | SQLite 복구, 불명확 외부 moderation은 수동 확인 |
| T29 | Guild 동시 방 생성 | 1개만 예약 성공 |
| T30 | 장기 연결/queue 폭주 | bounded queue, 명시 pause/resync |
| T31 | 360/768/1440px, 10명, 긴 글자 | 카드 무겹침, 읽기/조작 가능, 클릭/키보드 정상 |
| T32 | 정상/강제 종료 및 재경기 | 점수 리셋, 복구/봇 퇴장, 이전 game event 무시 |

## 3. 실제 음성 성능 PoC
테스트 채널에서 3/6/10명, 각자 동의. 사전 라벨한 금칙어 표기 및 다양한 조사/어미/합성어/비슷한 발음, 짧은 말버릇, 빠른 말, 동시 발화, 마이크 잡음, Discord mute/unmute, 참가 이탈/재입장, DAVE 재키잉. 단어마다 정답/비정답 발화 포함; 실제 오디오/전체 transcript 영속 저장하지 않고 테스트 담당자가 라벨/판정 결과 집계.
| metric | 정의 | 목표(제안) |
|---|---|---|
| Recall | TP/(TP+FN), 동일 발화 단위 | ≥95% |
| False positive rate | FP/(FP+TN), 비금칙어 발화 기준 | ≤2% |
| Precision | TP/(TP+FP) | 기록 |
| End-to-end delay | 실제 발화 종료 → actor 적발 commit (효과음/웹 렌더 별도) | p95 ≤3초 |
| 지속성 | 30분 이상, DAVE join/leave/재연결 | 설명 없는 유실 없이 완료 |
| 큐 | 길이/드롭/처리 시간 | 지속 증가 없음 |
모델/Provider 후보별 동일 시나리오 비교; 테스트별 sample count/발화 난이도/동시성/hardware/버전/측정 방법/실패 이유 기록. confidence intervals 또는 표본 한계 명시. 통과 전 생산 정확도 주장 금지.

## 4. 자동화 목표
unit: 게임 엔진/matcher/normalization/assignment/score/clock; integration: room actor/REST/WS/SQLite/mock Discord/STT/재접속; E2E: 3 browser contexts 로그인 mock → 양 모드/질문/추천/추리/결과.
CI는 lint/typecheck/unit/integration/build/E2E mock 실행; 실제 Discord 및 cloud STT는 별도 opt-in 수동 테스트이며 실 운영 token을 CI에 강제하지 않음.
릴리스 게이트: T01~T32 통과 및 실제 Phase 0 evidence. 외부 STT 사용 동의/데이터 정책, 음소거 복구 실증 없는 배포 금지.

## 5. 로컬 호스팅 추가 검증
T33: start/stop 중복 실행, graceful shutdown 및 ledger 보존. T34: 실제 Funnel HTTPS/WSS 및 OAuth callback, 10인 30분 연결. T35: STT worker와 관리 포트 비노출, 다른 Tailscale 서비스 정상 유지. T36: Windows GPU 및 게임 동시 구동 성능/Cloud 전환 동의. LOCAL_HOSTING.md 참조.
