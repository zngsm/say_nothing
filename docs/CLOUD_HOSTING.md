# Zasmine · 클라우드 운영 안내

CLOUD01 · 2026-12-30 · 운영 전 검증용

## 구성과 비용

- 한 프로세스가 Discord 로그인, 슬래시 명령, 웹, 게임방, DAVE 수신·음소거를 담당한다. 같은 Discord 서버에서도 채널별로 방을 하나씩 만들 수 있다. 전체 10개 방, 방별 대기자 포함 10명, 음성 게임은 모든 방 합쳐 1개다. 게임 중인 사람이 채널을 옮겼다면 다시 로그인한다. 기존 방의 자리는 복귀 유예 후 정리된다.
- Oracle Cloud의 Always Free 표시가 있는 홈 리전 A1을 사용한다. 현재 무료 계정 환산치인 2 OCPU, 메모리 12 GB, 기본 부트 디스크 1개 범위에서 생성 가능 여부와 예상 비용을 확인한다. 춘천은 A1 생성 제외 지역이다. 용량 부족이나 유휴 VM 회수로 서비스가 중단될 수 있다. 유료 업그레이드나 추가 자원을 자동 생성하지 않는다. [OCI 무료 정책](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)
- Modal에서 전용 Workspace를 만든다. Usage & Billing에서 Starter 컴퓨팅 크레딧과 잔여 한도, 사용 주기를 확인한다. **Workspace budget $25 이하, Spend limit $0** 설정이 모두 가능한 경우에만 적용한다. $0 설정이 불가능하거나 유료 자원이 있으면 GPU 배포를 보류하고 일반 게임만 운영한다. 확인 전에는 MODAL_LIMITS_CONFIRMED=false를 유지한다. 설정값은 운영자 확인 표시다. 앱이 실제 공급자 한도를 조회하거나 바꾸지는 않는다. 이미지 빌드와 부대 비용도 확인한다. [Modal 요금](https://modal.com/pricing) · [예산 및 순지출 상한](https://modal.com/docs/guide/budgets)
- T4 0~1개, 유휴 축소 창 60초. 준비 완료 시 빈 요청으로 모델을 준비한다. 이후 발화가 없으면 자동 축소되며 장시간 조용하다가 첫 발화를 하면 지연될 수 있다. 기본 25시간은 UTC 기준 최근 32개 날짜에 대한 **추정 사용 시간**이다. 시작·재시작 또는 60초 이상 간격이면 150초를 예약하고 연속 호출은 경과 초로 계산한다. 클라우드에 요청하기 전에 SQLite에 기록한다. 과금계와 차이가 있어 0원 보장은 불가능하다. [Modal 자동 확장](https://modal.com/docs/guide/scale)
- 원음은 계정·질문·금칙어 없이 16 kHz 모노 PCM으로 인증된 Modal 엔드포인트에 보낸다. 운영자와 참가자가 외부 전송 및 서비스 제공자의 데이터 처리 조건을 확인한 뒤 동의해야 한다. 애플리케이션은 원음과 전체 전사를 기록하지 않는다. 개인화에 별도 동의한 사용자의 제한 어휘 횟수는 호스트에 남는다.

## 배포 전 준비

1. ZIP을 Linux 호스트의 전용 디렉터리에 풀고 Docker Engine, Compose v2 및 Tailscale을 준비한다. Tailscale 로그인 후 이 호스트의 전체 DNS 이름을 확인한다. 호스트에 8766 포트를 외부 공개하지 않는다. [Tailscale Funnel 안내](https://tailscale.com/kb/1311/tailscale-funnel)
2. .env.example을 .env로 복사하고 편집기에서 DISCORD_BOT_TOKEN, DISCORD_CLIENT_ID, DISCORD_CLIENT_SECRET, PUBLIC_BASE_URL 및 DISCORD_REDIRECT_URI를 직접 입력한다. URL은 https://호스트이름.tailnet이름.ts.net 형태이며 끝에 슬래시를 붙이지 않는다. 콜백은 같은 주소에 /auth/discord/callback을 붙인다. Discord 개발자 포털에도 새 콜백을 추가한다. ENABLE_MOCK=false를 유지하며 서버·채널 ID는 비워 둔다. Compose는 자동 채널 탐색과 3인 이상 금칙어 규칙을 사용한다. 컨테이너 UID 10001이 .env를 읽을 수 있도록 호스트에서 chmod 600 .env 후 setfacl -m u:10001:r .env 를 적용한다. 키는 채팅이나 Git에 올리지 않는다.
3. 일반 게임만 켤 때는 STT_MODE=OFF로 둔다. 기존 Windows 개발 환경은 STT_MODE=LOCAL을 유지한다. 클라우드 이미지에는 로컬 GPU 런타임을 넣지 않는다.
4. 음성 게임까지 쓰려면 별도 환경에서 deploy 디렉터리만 열어 아래 명령으로 확인한다. 인증과 배포는 운영자 승인 및 한도 확인 이후에만 실행한다.

```sh
python -m pip install -r modal-requirements.txt
python check_worker.py
python -m modal setup
python -m modal deploy modal_stt.py
```

5. Modal 대시보드에서 전용 Proxy Token 한 쌍을 발급한다. 호스트 .env에 MODAL_STT_URL(배포한 https://…modal.run 주소), MODAL_PROXY_KEY, MODAL_PROXY_SECRET, MODAL_MAX_HOURS=25를 입력한다. 지출 차단을 확인한 뒤 STT_MODE=MODAL과 MODAL_LIMITS_CONFIRMED=true로 변경한다. 일반 Modal 계정 토큰과 프록시 토큰은 용도가 다르다. [프록시 인증](https://modal.com/docs/guide/webhook-proxy-auth)

## 검증 후 전환

패키지 루트에서 아래 명령으로 빌드한다. compose의 변수 치환용 환경 파일은 비워 두고 서비스는 읽기 전용 .env 마운트를 사용한다.

```sh
docker compose --env-file /dev/null config --quiet
docker compose --env-file /dev/null build
```

검증은 별도 테스트 봇으로 진행하거나 기존 호스트에서 게임 종료와 음소거 복구를 확인하고 중단한 뒤 진행한다. 같은 봇을 두 호스트에 동시에 연결하지 않는다. 미해결 음소거가 있으면 이전 호스트의 원장과 감사 로그로 먼저 해결한다. 개인화 데이터와 기존 계정 세션은 패키지에 포함하지 않는다. 기존 대기실·진행 중 게임은 이전되지 않는다. 테스트용 외부 접속도 승인받고 실행한다.

```sh
docker compose --env-file /dev/null up -d
docker compose --env-file /dev/null ps
sudo tailscale funnel --bg 8766
sudo tailscale funnel status
docker compose --env-file /dev/null exec zasmine python -m backend.cloud
```

같은 서버의 두 일반 음성 채널에서 각각 /게임을 입력하고 서로 다른 방장·참가자·투표 결과를 확인한다. 한 방에서 동의 후 음성 게임을 열고 다른 방은 일반 게임만 시작되는지 확인한다. 실제 음성 매핑과 인식 지연, 동의 철회, 발음 읽기, 서버 음소거와 복구, 60초 이상 무발화 후 재시작 및 공급자 사용량을 점검한다. 통과와 운영자 승인 후에만 정식 공개한다.

## 중지 및 복구

게임 종료와 음소거 복구를 먼저 확인한다. 전용 호스트에서 아래처럼 중지한다. 운영 환경을 바꿀 때는 새 .env와 마운트를 반영하도록 컨테이너를 재생성한다. 볼륨을 삭제하면 원장과 사용량을 잃으므로 down -v는 금지한다. 클라우드 사용을 완전히 중단할 때는 Modal 대시보드에서도 앱을 중지하고 프록시 토큰을 폐기한다.

```sh
sudo tailscale funnel 8766 off
docker compose --env-file /dev/null stop
```
