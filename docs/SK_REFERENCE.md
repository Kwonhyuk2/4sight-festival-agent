# SK Networks AI Camp 저장소 참고 기록

참고 대상: https://github.com/orgs/SKNETWORKS-FAMILY-AICAMP/repositories

4Sight는 저장소의 화면이나 코드를 복제하지 않고, 공개 프로젝트에서 반복적으로 확인되는 제품 구성 원칙을 참고해 지역 축제 기획 업무에 맞게 다시 설계했습니다.

## 확인한 공개 프로젝트

- [SKN35-FINAL-3TEAM · Agent Argus](https://github.com/SKNETWORKS-FAMILY-AICAMP/SKN35-FINAL-3TEAM)
  - 에이전트 실행부와 사용자 워크플로를 분리하고, 프런트엔드에서 실행 흐름을 확인하는 구조를 참고했습니다.
- [SKN35-FINAL-1TEAM · 헤디](https://github.com/SKNETWORKS-FAMILY-AICAMP/SKN35-FINAL-1TEAM)
  - 서비스 계층이 상태 전환과 승인 흐름의 주체가 되는 원칙을 참고했습니다.
- [SKN36-FINAL-2TEAM · 본가탈출](https://github.com/SKNETWORKS-FAMILY-AICAMP/SKN36-FINAL-2TEAM)
  - 복잡한 의사결정을 단계별 사용자 흐름으로 바꾸고 모바일 UI를 별도 고려하는 구성을 참고했습니다.
- [SKN34-FINAL-2TEAM · VISHUE](https://github.com/SKNETWORKS-FAMILY-AICAMP/SKN34-FINAL-2TEAM)
  - React Native 기반 모바일 서비스와 핵심 기능 중심의 화면 구성을 참고했습니다.
- [SKN27-FINAL-1Team · 밥벌이](https://github.com/SKNETWORKS-FAMILY-AICAMP/SKN27-FINAL-1Team)
  - React·Vite 기반의 생활형 서비스, 데이터 등록과 추천, 캘린더 연동 흐름을 참고했습니다.

## 4Sight에 반영한 원칙

1. 사용자는 전문 Agent를 개별 실행하지 않고 오케스트레이터와 먼저 대화합니다.
2. 시장·뉴스, 공공 축제 데이터, 수요예측, 기획, 제약검증을 역할별로 분리합니다.
3. 실행 결과와 근거를 화면에서 추적할 수 있게 표시합니다.
4. 승인 전 기획서 생성을 서비스 계층에서 차단합니다.
5. 데스크톱은 작업 밀도가 높은 네이티브 워크스페이스, 모바일은 현장에서 확인하기 쉬운 반응형 화면으로 나눕니다.
6. 모바일은 하단 내비게이션과 44px 이상의 터치 영역을 사용합니다.

## 차별화

- 구매·공급망 앱의 녹색 기업형 대시보드와 분리하기 위해 4Sight는 클레이 색상과 아이보리 바탕의 문화행사 편집실 톤을 사용합니다.
- 지역 축제 캘린더, 행사 규모·장소·주최기관 상세, 시연 데이터 경고, 프로그램 실제 참여 데이터 기반 수요 검토는 4Sight 고유 업무 규칙입니다.
- 참고 저장소의 소스 코드, 로고, 화면 배치, 문구를 복사하지 않았습니다.
