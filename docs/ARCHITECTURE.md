# 4Sight 아키텍처

## 대화형 오케스트레이터 중심 구조

```mermaid
flowchart TD
  U[행사기획 담당자] --> O[4Sight Conversation Orchestrator]
  O --> I[의도·브리핑 번호 확인]
  I --> N[시장·뉴스 Agent]
  I --> F[축제 데이터 Collector]
  N --> B[Briefing Service]
  F --> B
  A[(프로그램별 실제 참여 실적)] --> D[수요예측 Agent]
  D --> B
  B --> R[기획 Agent + 제약검증 Agent]
  R --> G{담당자 승인?}
  G -- 아니오 --> X[기획서 생성 차단]
  G -- 예 --> P[근거 추적 기획서]
  B --> DB[(SQLite)]
  P --> DB
```

사용자는 각 Agent를 직접 조작하지 않습니다. 앱 맨 앞의 오케스트레이터가 요청을 이해하고 필요한 전문 Agent와 결정론적 도구를 호출합니다.

## 앱 계층

```text
브라우저 앱
  └─ HTTP API / AppController
      └─ ConversationOrchestrator
          └─ FestivalAgentService
              ├─ NewsCollector
              ├─ FestivalCollector
              ├─ DemandForecaster
              ├─ Approval Gate
              └─ Planning Generator
                  └─ SQLite
```

- 대화 라우팅과 승인 대상 확인은 오케스트레이터가 담당합니다.
- 수집·예측·승인 상태 변경은 테스트 가능한 코드로 수행합니다.
- 향후 대규모 언어 모델을 연결해도 승인 게이트와 데이터 부족 보류 규칙은 서비스 계층에 남습니다.

## 공개 앱과 운영체제 호환성

- Python 패키지: `foursight`와 `foursight-morning` 명령 제공
- 실행 플랫폼: Windows, macOS, Linux
- 컨테이너: Docker Compose로 동일 런타임 제공
- 저장 경로: `FOURSIGHT_DATA_DIR` 또는 운영체제 표준 사용자 데이터 경로
- 패키지 리소스: 웹 UI와 기본 입력 JSON을 wheel 안에 포함
- 자동 실행: 앱 내장 `DailyScheduler` 또는 macOS LaunchAgent
- CI: GitHub Actions에서 3개 운영체제와 Python 3.9·3.12 검증

## 수요예측 규칙

- 입력: `program_attendance`, 대상 일치도, 회차당 정원, 회차 수
- 동일 대상 가중치: `1.0`, 다른 대상: `0.7`
- 범위: 가중 평균의 약 ±15%
- 상한: `capacity_per_session × sessions`
- 프로그램 실적 없이 전체 방문객만 있는 경우: `insufficient_data`

이는 근거 추적을 우선하는 MVP 기준입니다. 실제 실적이 축적되면 기존 `4sight_model`의 학습·검증 파이프라인으로 교체할 수 있습니다.

## 승인 및 감사 추적

- 브리핑 상태: `pending` → `approved`
- 승인자와 승인 시각 저장
- 기획서는 승인된 `briefing_id`와 1:1 연결
- 승인 전 생성 요청은 서비스 계층에서 차단
- 번호 없는 승인 명령은 실행하지 않고 확인 요청

## 다음 확장점

- 실제 프로그램 운영대장 업로드와 스키마 검증
- 예산·인력·일정 정량 제약 검사
- 기상·교통·숙박·검색량 신호 결합
- 사용자 로그인과 조직별 권한
- 클라우드 데이터베이스와 다중 사용자 동시 편집
- 수집 실패 재시도·알림·관측성 대시보드
