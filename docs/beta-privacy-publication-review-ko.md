# 현재 비공개 베타 개인정보처리방침 게시 준비 (내부 검토)
정식 가입 개방과 별개로 현재 처리에 대한 공개 필요성을 검토한다. 이 문서는 공개 방침이 아니다.

2026-12-26 재검토. [게시 점검표](beta-privacy-publication-gates.json)의 8개 항목은 모두 보류 상태다. 부분 검증을 승인 증거로 자동 승격하지 않는다.

| 점검 ID | 확인한 범위 | 남은 확인 |
|---|---|---|
| guest-logs | [소스 검사](../tests/open-signup-lab/guest-search-source.test.mjs) 및 [격리 Chromium 검사](../tests/open-signup-lab/guest-search-privacy-test.py) 통과. 검색 중 추가 HTTP 요청 0건, 검사 시점 주소·웹 저장소에서 가상 검색어 미검출 | 운영 배포본의 요청과 호스팅 IP·검색어 로그 범위 및 기간 별도 확인 |
| oauth-scope-and-basis | [v4](privacy-policy-review-v4-ko.md)에 Google 로그인 표시 항목과 인증·앱 저장 범위 구분 | 운영 프로젝트 일치, 최종 요청 scope, 처리 근거 확인. 전체 인증 URL·토큰 저장 금지 |
| optional-data-basis | [가상 계정 8건](../tests/open-signup-lab/profile-minimization.test.mjs)과 [모바일 설정 삭제](../tests/open-signup-lab/profile-delete-ui-test.py) 통과. 화면 조회 시 행 생성 없음. 빈 설정을 직접 저장하면 회원 ID 및 빈 기본값을 전송하고 확인 기준일은 별도 관리 | 선택 항목별 목적·처리 근거, 실제 운영 DB의 저장·삭제 및 다른 기기 동기화 확인 |
| provider-transfers | [공급자 검토표](provider-transfer-retention-review-ko.md)에 도쿄 기본 DB와 별도 로그 경로 구분 | 실제 계약별 수령자·연락처·국가·이전 항목과 방법·기간·근거·거부 절차 대조 |
| rights-channel | 업무 메일 송수신 확인, [합성 요청](../tests/open-signup-lab/rights-case-triage-test.py)으로 통지 실패·재시도 확인 | 본인·대리권 확인 및 안전한 전달, 법정 기한과 예외의 실제 운영 검증 |
| deletion-path | 지정 계정 탈퇴 이력, [가상 삭제](../tests/open-signup-lab/retention-erasure-test.py) 결과 불명확 시 종결 차단 | 일반 회원 탈퇴 및 대체 접수부터 결과 통지까지 검증 |
| retention-implementation | [운영 기준](privacy-retention-operations-ko.md) 및 가상 사본 5종, 예외 기한 만료 확인 | 메일·다운로드 사본의 실제 파기와 공급자 잔존 기록, 예외 만료 후 조치 확인 |
| effective-date-and-approval | [결정 기록](legal-publication-decisions-ko.md)상 보유·파기 기준과 내부 7일 목표 승인 | 최종 문안·시행일·게시 경로 승인. 가입 개방은 별도 결정 |

[GitHub Actions 51925071696](https://github.com/intohappyquote-ai/opportune/actions/runs/51925071696)은 격리 커밋 `23da3ace5000f7e8e88cd2c7fc7aaca80a601a4d`에서 실행했다. 가상 공고 1건과 인증 설정 미제공 조건으로 홈 영문 검색, 탐색 결과 없음, 한글 재검색을 확인했다. 초기 로딩 이후 관찰 구간에서 HTTP 요청을 집계하고 URL 및 localStorage·sessionStorage의 검색어를 검사했다. 서비스 워커는 차단했다. 운영 인증 설정, 배포 환경 및 공급자 로그는 검증 범위에서 제외했다. 워크플로 파일 변경 시 고정 커밋을 검사하므로 후속 코드에 결과를 자동 적용하지 않는다. 가상 요청 테스트는 실계정 조치를 수행하지 않는다.

기존 테스트 회원의 권리 행사와 비회원 검색은 유지한다. 확인되지 않은 사항을 사실로 게시하지 않는다. 신규 가입 개방, 비용, 운영 설정 변경 및 실제 데이터 처리 변경은 별도 승인 대상이다.

[격리 검증 51925427501](https://github.com/intohappyquote-ai/opportune/actions/runs/51925427501) · 가상 인증과 메모리 저장소에 실제 설정 동기화 모듈 및 모바일 화면을 연결했다. 삭제 요청 후 행이 남는 경우와 결과 조회가 실패하는 경우 성공으로 처리하지 않는다. 화면에서 재조회 후 삭제를 재시도하고 설정 0건, 저장 공고 1건, 회원 화면 유지를 확인했다. 계정 탈퇴나 실제 운영 데이터 파기 검증은 포함하지 않는다.
