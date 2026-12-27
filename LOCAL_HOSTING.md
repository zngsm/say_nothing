# 로컬 호스팅 및 무도메인 운영 — v2.0 보완 명세
2026-12-24 | 운영 기본 방향 확정, 구현/성능 미검증

## 요구사항
- 지인 최대 10명, 필요할 때만 게임 서버 켜기. 상시 유료 VPS, 도메인 구매, 별도 프론트엔드 호스팅은 필수 아님.
- 기존 Windows PC(i5 13세대, RTX 3060 Ti, RAM 32GB, SSD 1TB)를 우선 운영 후보. Mac은 개발 가능. STT와 게임 동시 수행 성능 미검증.
- Tailscale Funnel을 우선 후보로 채택. 제공되는 HTTPS hostname 이용, 동일 hostname 유지 시 Discord OAuth Redirect URI도 한 번 등록. 친구에게 Tailscale 설치 요구하지 않음.
- Local STT 기본 후보, Cloud STT 선택 가능. 별도 외부 전송 동의 필수; GPU 경합 시 Cloud 전환을 고려. 운영자가 STT 모드를 환경변수로 선택(게임 방장 UI 설정 추가 금지).
- 고정 신규 서버·도메인 비용 0원을 목표. 전기료, 선택적 Cloud API 사용량 제외. 무료 서비스 조건/대역폭/STT 성능은 실제 확인 필요.

## 구조
    친구 웹 브라우저 -- HTTPS/WSS --> Tailscale Funnel
                                        |
                                로컬 HTTP 앱 포트
                                React + FastAPI + WS
                                        |
                             Discord Bot / SQLite ledger
                                        |
                             Local STT 또는 Cloud STT
    Discord 음성 서버 <------ 별도 Discord 연결 ------> Bot
음성 패킷은 Funnel을 경유하지 않는다. 웹/REST/WS를 동일 origin으로 제공. 애플리케이션 포트만 Funnel에 노출. STT worker, SQLite, Docker API, 개발 디버그 포트 및 관리 엔드포인트 공개 금지.

## 사전 준비 (사용자 직접)
1. Discord Developer Portal에서 앱/봇 생성, 테스트 Guild 설치 및 필요한 권한 설정.
2. Windows에 Tailscale 설치 및 로그인, 관리자 콘솔에서 Funnel 활성화 승인. MagicDNS/HTTPS 등 필요 설정 확인.
3. 실제 공개 hostname 확인 후 Discord OAuth Redirect URI 등록. 예시: https://<실제-funnel-hostname>/auth/discord/callback. 예시를 그대로 등록하지 않는다.
4. .env에 PUBLIC_BASE_URL, DISCORD_REDIRECT_URI, DISCORD_BOT_TOKEN, DISCORD_CLIENT_ID, DISCORD_CLIENT_SECRET, SESSION_SECRET 입력. Cloud API 키는 선택.
5. Docker Desktop/WSL2/CUDA 또는 native 환경 설치·권한은 Codex가 진단하고 필요한 경우 사용자에게 안내. 실제 Windows에 접근할 수 없는 클라우드 환경에서는 수행했다고 주장 금지.

## 실행 자동화 (구현 목표)
- start.bat 또는 start.ps1: 중복 실행 검증 → 환경변수/포트/디렉터리 확인 → 앱 + 선택 STT worker 시작 → 이전 음소거 ledger reconciliation → health check → Funnel 활성화(사용자가 설정·승인한 경우만) → HTTPS 주소와 OAuth 일치 여부/상태 표시.
- 종료: 신규 참가 및 라운드 시작 차단 → 진행 중 게임 종료 요청 → pending STT 취소 및 봇 소유 mute 복구 → 실패 상태 영속 기록 및 사용자 알림 → 봇 퇴장 → 앱 종료 → 해당 게임 Funnel만 종료. 모든 Tailscale 설정 일괄 reset 금지. 동일 장비의 다른 서비스 중단 금지.
- stop.bat 또는 stop.ps1: graceful shutdown이 실패하더라도 ledger 삭제 금지. 재실행 시 reconciliation, 모호한 외부 관리자의 mute 변경은 자동 해제 금지.
- health/readiness: App, Discord gateway/voice, selected STT provider, SQLite write, restore pending. 공개 health는 비민감 상태만 반환.
- 로컬 Docker Compose 우선 검토하되 GPU 및 Discord UDP/voice 호환성 검증 조건. 필요 시 native 실행 방식을 적용하고 runbook에 기록.
- 무료 Funnel hostname 변경 시 OAuth Redirect URI/Origin 갱신 안내. 임시 Quick Tunnel은 테스트용 대안; 고정 URL을 보장하지 않는다.

## 인수 기준
- 실제 공개 URL에서 다른 네트워크의 참여자가 설치 없이 로그인 및 방 참가 가능.
- 10명의 WSS 연결로 30분 이상 안정성/재접속/상태 동기화 실측.
- 플레이 종료 후 외부 접근 종료, 소유 음소거 복구와 ledger 유지.
- STT local 부하 및 GPU 동시 사용 시 지연/실패율 측정, 부족하면 동의한 Cloud 모드 검증.
- 실험하지 않은 결과는 NOT_RUN. Tailscale Funnel의 서비스 자체 대역폭 수치는 공개 문서에서 확인되지 않았으므로 임의로 보장하지 않는다.
- 공식 참고: https://tailscale.com/docs/features/tailscale-funnel ; https://docs.discord.com/developers/topics/oauth2
