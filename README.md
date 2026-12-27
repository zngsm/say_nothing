# DON'T SAY IT! v2.0 · Web

Discord 음성 채널에서 친구들과 함께하는 한국어 금칙어 게임입니다. 각자 다음 참가자의 금칙어를 정하고, 자신의 단어를 추리합니다. 점수 경쟁과 서바이벌을 지원합니다. Windows 로컬 호스팅용 개발 버전입니다.

## 음성 없이 로컬 데모 실행

Windows에서 Python 3.12, Node.js 22.16.0, Microsoft Edge를 준비하세요. PowerShell에서 저장소 루트를 기준으로 실행합니다.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.lock
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\.venv\Scripts\Activate.ps1
.\start-demo.bat
```

브라우저 프로필 세 개에서 http://127.0.0.1:8765 를 열고 서로 다른 자리를 선택합니다. 데모 포트는 외부에 공개하지 마세요.

## Discord 음성 테스트

[운영 가이드](docs/RUNBOOK.md)와 [로컬 호스팅 명세](LOCAL_HOSTING.md)를 먼저 읽어 주세요. 실제 호스트는 별도 Python 런타임, Node 실행 파일, poc 의존성, GPU 음성 인식 모델, Discord 봇과 OAuth, Tailscale 설정이 필요합니다. 실행 경로는 start-web.bat 및 backend/live.py를 확인하세요.

.env.example을 .env로 복사하고 비밀값은 로컬에서만 입력합니다. 원음, 전사, 개인화 통계, 음소거 원장, 설치된 런타임 및 계정 인증 정보는 이 저장소에 포함하지 않습니다. 음성 인식은 참가자 동의가 필요하며 서바이벌은 실제 서버 음소거를 사용합니다.

## 문서와 검증

- [게임 규칙](GAME_RULES.md) · [구조](ARCHITECTURE.md) · [API](API_SPEC.md)
- [테스트 계획](TEST_PLAN.md) · [개발 기록과 미검증 사항](docs/PROGRESS.md)

이 저장소는 웹 버전을 보관합니다. Steam 데스크톱 버전은 별도 프로젝트로 분리할 예정입니다.
