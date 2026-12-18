# -96s
AI해커톤

## CCIS와 다사랑보험 자동설계

[CCIS v0.22](CCIS_v0.22/START_HERE.md)와 [다사랑보험 웹 소스](dasarang-private/README.md)를 함께 관리합니다. 시연용 데이터에는 계약자 10곳과 거래 연결 172건이 들어 있습니다. 웹 소스의 기준은 버전 11입니다.

## 내 컴퓨터에서 실행하기

1. GitHub에서 초대를 수락한 뒤 저장소를 복제합니다.
   ```sh
   git clone https://github.com/hyxxsu-sudo/-96s.git ccis-dasarang
   cd ccis-dasarang
   ```
2. Python 3.11 이상을 준비합니다. [CCIS_v0.22](CCIS_v0.22/) 폴더에서 macOS는 `./CCIS.command`, Windows는 `start.bat`를 실행합니다. 처음에는 패키지 설치에 인터넷이 필요합니다.
3. [로컬 CCIS](http://127.0.0.1:8001/)에 접속합니다. 첫 로그인과 비밀번호 변경 방법은 [실행 안내](CCIS_v0.22/README.md)를 확인하세요. 각자 만든 DB와 비밀번호는 공유되지 않습니다.

## 함께 수정하기

작업 전 GitHub 이슈에 담당자와 변경 범위를 적어 주세요. 각자 최신 main에서 작업 브랜치를 만듭니다.

```sh
git switch main
git pull --ff-only
git switch -c feature/design-review
```

브랜치 이름은 작업에 맞게 바꿉니다. 변경한 파일만 선택해 커밋하고 GitHub에서 main을 대상으로 Pull Request를 엽니다. 예를 들어 설계 화면을 수정했다면 다음과 같이 진행합니다.

```sh
git status --short
git add CCIS_v0.22/static/designer.html
git diff --cached --stat
git commit -m "설계 검토 화면 개선"
git push -u origin HEAD
```

검토 요청에 수정 이유와 테스트 결과를 남깁니다. React 소스를 수정했다면 `CCIS_v0.22/frontend`에서 `npm ci`와 `npm run build`를 실행해 생성된 `static/app.js`도 확인합니다.

## 설계 화면과 웹 인증 확인하기

Node.js 24와 npm을 준비하고 저장소 최상위에서 실행합니다. Windows에서는 Git Bash를 사용합니다. 웹 인증 테스트는 임시 키와 메모리 DB를 사용합니다.

```sh
npm ci --prefix CCIS_v0.22/frontend
node CCIS_v0.22/test_navigation.js
(cd dasarang-private && bash scripts/build.sh && node scripts/validate-artifact.mjs)
node tests/test-auth.cjs "$PWD/dasarang-private"
```

## 자료와 운영 환경 관리

- 저장소에는 시연용 자료만 둡니다. 실제 고객 자료, 이력서, 신청서, 개인 DB, 비밀번호, 토큰, 배포 키를 올리지 마세요. 커밋 전에 변경 내역을 확인합니다.
- 웹 인증 테스트 파일은 기존 배포 문서의 `outputs/dasarang-login/test-auth.cjs`를 이 저장소의 `tests/test-auth.cjs`로 옮겨 담았습니다.
- GitHub에 병합해도 운영 사이트에 자동 배포되지 않습니다. 운영 배포는 별도 권한과 릴리스 키가 필요하며 사이트 담당자가 진행합니다.
