# 4Sight macOS 설치 가이드

## 1. 준비 사항

- 운영체제: macOS 13 이상 권장
- 권장 화면: 1280×720 이상
- **이 Mac에 관하여**에서 `칩: Apple M…`이 표시되면 Apple Silicon용, `프로세서: Intel…`이 표시되면 Intel용을 받습니다.
- Python을 별도로 설치할 필요가 없습니다.

## 2. 다운로드

1. [4Sight 최신 GitHub Release](https://github.com/Kwonhyuk2/4sight-festival-agent/releases/latest)의 **Assets**를 엽니다.
2. Mac에 맞는 `4Sight-macOS-AppleSilicon.zip` 또는 `4Sight-macOS-Intel.zip`을 받습니다. **Source code (zip)**은 설치팩이 아닙니다.
3. ZIP 파일의 압축을 풉니다.

## 3. 설치와 첫 실행

1. 압축을 푼 폴더의 `4Sight.app`을 `응용 프로그램` 폴더로 드래그합니다.
2. Finder에서 `4Sight.app`을 **Control-클릭 또는 오른쪽 클릭 → 열기**로 실행합니다.
3. 확인 창이 나타나면 파일이 공식 GitHub 저장소의 성공한 CI 실행에서 받은 배포본인지 확인한 뒤 **열기**를 선택합니다.

앱은 임시(ad-hoc) 서명되어 있지만 Apple Developer ID 공증은 받지 않았습니다. 일반적인 더블클릭 실행이 차단될 수 있습니다. 그래도 열리지 않으면 다음 순서로 허용합니다.

1. **시스템 설정 → 개인정보 보호 및 보안**을 엽니다.
2. 4Sight 차단 안내 옆의 **확인 없이 열기** 또는 **그래도 열기**를 선택합니다.
3. 다시 4Sight를 실행합니다.

첫 실행 시 네트워크 없이 확인할 수 있는 시연용 브리핑이 만들어집니다. 시연용 데이터는 실제 의사결정이나 대외 제출에 사용하면 안 됩니다.

## 4. 업데이트

1. 4Sight를 종료합니다.
2. GitHub Releases에서 현재 Mac에 맞는 최신 ZIP을 내려받습니다.
3. 새 `4Sight.app`으로 응용 프로그램 폴더의 기존 앱을 교체합니다.

사용자 데이터는 앱 내부가 아니라 다음 위치에 저장되므로, 앱을 교체해도 일반적으로 유지됩니다.

```text
~/Library/Application Support/4Sight/data/foursight.db
```

## 5. 삭제

1. 4Sight를 종료합니다.
2. 응용 프로그램 폴더의 `4Sight.app`을 휴지통으로 이동합니다.
3. 데이터까지 완전히 지우려면 `~/Library/Application Support/4Sight` 폴더를 별도로 삭제합니다.

> 데이터 폴더를 삭제하면 저장한 사용자 설정, 브리핑, 승인 기록과 기획서를 복구할 수 없습니다.

## 6. 문제 해결

### 앱이 손상되었다는 메시지가 표시될 때

- 파일을 공식 GitHub 저장소에서 다시 내려받습니다.
- ZIP 압축을 완전히 푼 뒤 실행합니다.
- 터미널 명령으로 보안 속성을 강제로 제거하기보다 **개인정보 보호 및 보안 → 그래도 열기** 절차를 사용합니다.

### 화면이나 데이터 초기화가 필요할 때

4Sight를 종료한 뒤 `~/Library/Application Support/4Sight`를 백업하고 이름을 변경한 다음 다시 실행합니다. 새 데이터베이스가 생성됩니다.

## 7. 보안 안내

- 공식 GitHub 저장소와 성공한 CI 실행에서 받은 파일만 사용하세요.
- 현재 빌드는 Apple 공증 배포본이 아니므로 조직 외부에 공개 배포할 때는 Developer ID 서명과 공증이 추가로 필요합니다.
- API 키, 비밀번호, 접근 토큰을 채팅이나 소스코드에 입력하지 마세요.
- 기사·공문·공지 링크는 앱이 보존한 실제 `http://` 또는 `https://` 원문 주소만 엽니다.
