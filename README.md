# 4Sight Festival Agent

대화형 오케스트레이터를 첫 화면으로 사용하는 지역 축제 기획 Agent 앱입니다. 사용자의 요청을 받은 오케스트레이터가 뉴스·행사 수집, 수요예측, 제약검증, 승인, 기획서 생성 단계를 연결합니다.

**[최신 설치팩 다운로드](https://github.com/Kwonhyuk2/4sight-festival-agent/releases/latest)** · [Windows 설치 가이드](INSTALL_WINDOWS.md) · [macOS 설치 가이드](docs/INSTALL_MACOS.md)

## 핵심 흐름

```text
사용자 대화
  → 4Sight 오케스트레이터
  → 시장·뉴스 Agent / 축제 데이터 수집기
  → 수요예측 Agent
  → 기획 Agent / 제약검증 Agent
  → 담당자 검토·명시적 승인
  → 근거 추적 가능한 기획서
```

승인 대상 브리핑 번호가 명시되지 않으면 승인하지 않으며, 담당자 승인 전에는 기획서를 만들 수 없습니다.

## 네이티브 데스크톱 앱

네이비·화이트 화면, 행사 조건 선택, 팀 R&R, 발표 WBS는 **네이티브 앱**에서 사용할 수 있습니다. GitHub에서 내려받은 소스로 실행할 때는 `foursight-desktop`을 사용하세요. `foursight`로 실행하는 브라우저용 웹/API 화면은 별도 인터페이스이며 네이티브 앱과 화면이 다릅니다.

4Sight v0.5는 HTML을 감싼 화면이 아니라 **PySide6 네이티브 데스크톱 앱**입니다. 첫 화면은 대화형 오케스트레이터이며, 별도의 `검토·승인` 화면에서 수집된 축제를 1~4추천으로 비교하고 여러 후보를 직접 체크할 수 있습니다. 선택한 축제에는 실제 URL이 있는 기사·공문·공지·공식 안내 원문만 연결하고, 담당자 승인 전에는 기획서를 만들 수 없습니다. `기준정보 설정`은 왼쪽 정렬의 `사용자 설정`·`페르소나 설정` 탭으로 나뉘며, 6개 질문의 복수 응답으로 네 페르소나 우선순위를 계산해 브리핑과 추천 순서에 적용합니다. 승인 기획서는 `4Sight 표준 축제기획서 v1.0`의 고정 섹션으로 생성되며, 원천 데이터에 없는 규모·예산 배분·운영 인력은 추정하지 않고 `정보 없음`, `지정 필요`, `승인 후 설정`으로 표시합니다.

아이콘은 QtAwesome 1.4.2, 범위 시각화는 pyqtgraph 0.13.7을 사용합니다. 두 패키지는 MIT 라이선스이며, 앱 번들에 `THIRD_PARTY_NOTICES.md`를 포함합니다.

GitHub Actions는 macOS `.app`, Windows `.exe` 폴더, Linux 실행 번들을 운영체제별로 직접 빌드합니다. 한 운영체제에서 다른 운영체제용 파일을 교차 빌드하지 않습니다.

### 설치 가이드

- [Windows 설치 가이드](INSTALL_WINDOWS.md)
- [macOS 설치 가이드](docs/INSTALL_MACOS.md)

배포 ZIP에는 해당 운영체제용 설치 가이드가 함께 포함됩니다. Windows는 x64용이며, macOS는 Apple Silicon용과 Intel용 중 자신의 Mac에 맞는 파일을 받으세요.

### 소스에서 네이티브 앱 실행

Python 3.9 이상에서 macOS, Windows, Linux를 지원합니다.

```bash
git clone https://github.com/Kwonhyuk2/4sight-festival-agent.git
cd 4sight-festival-agent
python -m pip install .
foursight-desktop
```

이번 설치본에는 [2027년 1월 2일 확인한 강원 겨울축제 일정·뉴스](docs/verified-winter-festivals-2027-01-02.md)가 포함됩니다. 처음 실행하거나 마지막 브리핑이 자료 확인 시점보다 오래된 경우, 검증 자료를 새 **검토 대기** 브리핑으로 가져옵니다. 기존 승인본은 변경하지 않습니다. `축제 탐색·승인`에서 일정과 출처를 확인하고, 담당자 승인 후 `승인 기획서`를 생성합니다. 새로운 자료를 조회하려면 `오케스트레이터 → 검색·분석`을 사용하세요.

## 웹/API 방식으로 다른 PC에서 실행

### 휴대폰에서 보기

Mac과 휴대폰을 같은 신뢰 가능한 Wi-Fi에 연결하고 프로젝트 폴더에서 다음 명령을 실행합니다.

```bash
python scripts/start_mobile.py
```

터미널에 표시되는 `http://...:8784` 주소를 휴대폰 브라우저에서 열고, 요청되면 함께 출력된 접근 토큰을 입력합니다. 모바일 화면은 하단 내비게이션으로 `기획실`, `캘린더`, `기획서`를 전환하며, 축제를 선택하면 기간·장소·규모·주최기관을 확인할 수 있습니다. 서버를 인터넷에 직접 공개하지 말고 같은 로컬 네트워크에서만 사용하세요.

### 방법 1 · Python 웹 앱 설치

```bash
git clone https://github.com/Kwonhyuk2/4sight-festival-agent.git
cd 4sight-festival-agent
python -m pip install .
foursight --open --seed --schedule
```

- Windows 간편 실행: `scripts\start_windows.bat`
- macOS·Linux 간편 실행: `./scripts/start_unix.sh`
- 접속 주소: <http://127.0.0.1:8784>
- `--schedule`: 앱이 실행 중인 동안 매일 오전 8시에 브리핑 생성
- 시간 변경: `--morning-hour 7`

### 방법 2 · Docker Desktop

```bash
# 암호학적 난수로 충분히 긴 토큰을 생성합니다.
export FOURSIGHT_ACCESS_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
docker compose up --build -d
```

Windows PowerShell에서는 `$env:FOURSIGHT_ACCESS_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(32))"`를 먼저 실행합니다. 첫 API 요청에서 웹 앱이 토큰을 묻고, 입력값은 해당 브라우저 탭의 세션 저장소에만 보관됩니다.

브라우저에서 <http://127.0.0.1:8784>를 엽니다. 데이터는 Docker 볼륨에 보존되고 앱은 재시작 후 자동 복구됩니다. `0.0.0.0` 등 외부 인터페이스에 바인딩할 때는 16자 이상의 `FOURSIGHT_ACCESS_TOKEN`이 없으면 서버가 시작되지 않습니다.

### 방법 3 · 소스에서 바로 실행

```bash
python -m foursight --open --seed --schedule
```

## 운영 데이터 위치

`FOURSIGHT_DATA_DIR` 환경변수로 저장 위치를 지정할 수 있습니다. 지정하지 않으면 운영체제 표준 사용자 데이터 폴더를 사용합니다.

| 운영체제 | 기본 경로 |
|---|---|
| Windows | `%APPDATA%\4Sight` |
| macOS | `~/Library/Application Support/4Sight` |
| Linux | `$XDG_DATA_HOME/4Sight` 또는 `~/.local/share/4Sight` |

SQLite 데이터베이스는 위 경로의 `data/foursight.db`에 생성됩니다.

## 실제 구현 기능

1. **대화형 오케스트레이터** — 브리핑 조회, 승인, 기획서 생성 요청을 안전하게 라우팅
2. **시장·뉴스 Agent** — Google News RSS에서 지역 축제·문화 행사·관광 축제 기사 수집
3. **축제 데이터 수집기** — 공공데이터포털 `전국문화축제표준데이터` 직접 조회 및 지역 필터링
4. **수요예측 Agent** — 프로그램 실제 참여 인원의 가중 평균, ±15% 범위, 승인 정원 상한 적용
5. **제약검증 Agent** — 예산·일정·인력·수용인원 확인 항목 관리
6. **승인 게이트** — 승인자·승인 시각·브리핑 번호 저장, 승인 전 기획서 생성 차단
7. **기획 Agent** — 승인된 브리핑만 대안 A/B와 근거 출처가 포함된 기획서로 변환
8. **아침 브리핑** — 앱 내장 스케줄러 또는 macOS LaunchAgent로 매일 실행
9. **월별 축제 캘린더** — 월 이동, 날짜별 축제 표시, 클릭 상세정보와 일정 미분류 표시
10. **네이티브 시각화** — 수요 최소–기준–최대 범위와 운영 정원 비교, 원천별 근거 수집 흐름, KPI 위계와 실제 Agent 상태

## 데이터 원칙

- 축제 전체 방문객 수를 개별 프로그램 수요로 사용하지 않습니다.
- `program_attendance`가 없으면 숫자 예측을 보류합니다.
- 뉴스 출처·링크·발행 시각과 축제 기준일·출처 URL을 보존합니다.
- 시연용 운영대장은 실시간 수집·검증 브리핑에 사용하지 않습니다. 실제 프로그램별 참여 기록이 없으면 수치 예측을 보류합니다.
- 대외 제출, 계약·발주, 현장 운영은 Agent 범위 밖이며 사람이 수행합니다.

## macOS 백그라운드 예약 설치

macOS에서 앱 실행 여부와 관계없이 오전 8시 브리핑을 만들려면 다음 명령을 사용합니다.

```bash
scripts/deploy_runtime.sh
```

설치되는 항목:

- `~/Library/LaunchAgents/com.foursight.morning.plist`
- `~/Library/Application Support/4Sight/`

## API

| 방식 | 경로 | 역할 |
|---|---|---|
| GET | `/api/health` | 상태 확인 |
| GET | `/api/state` | 브리핑·기획서 목록 |
| POST | `/api/briefings/run` | 새 브리핑 생성 |
| POST | `/api/briefings/approve` | 담당자 승인 |
| POST | `/api/plans/create` | 승인 브리핑 기반 기획서 생성 |
| POST | `/api/chat` | 대화형 오케스트레이터 |

## 개발과 검증

```bash
python -m unittest discover -s tests -v
python -m pip install build "pyinstaller>=6.10,<7"
python -m build
pyinstaller --noconfirm --clean packaging/foursight-desktop.spec
```

GitHub Actions가 고정된 Windows 2022, macOS 15 Intel, Ubuntu 24.04 환경과 Python 3.9·3.12 조합에서 테스트하고, Python 3.12로 각 운영체제의 설치형 실행 번들을 생성·실행 검증합니다.

## 프로젝트 구조

```text
foursight/
  app.py           HTTP API와 앱 Controller
  desktop.py       PySide6 네이티브 앱과 시각화
  desktop_calendar.py 월별 축제 캘린더와 날짜 처리
  orchestrator.py  대화 라우팅과 승인 명시성
  collectors.py    뉴스 RSS와 공공 축제 데이터
  forecast.py      설명 가능한 수요예측
  service.py       브리핑·승인·기획서 업무 규칙
  scheduler.py     운영체제 공통 일일 스케줄러
  paths.py         Windows·macOS·Linux 데이터 경로
  resources/       패키지에 포함되는 웹 UI와 기본 설정
web/index.html     UI 편집 원본
Dockerfile         공개 배포용 컨테이너
```

상세 설계: `docs/ARCHITECTURE.md`

SK Networks AI Camp 공개 저장소 참고 기록: `docs/SK_REFERENCE.md`

## 라이선스

MIT License
