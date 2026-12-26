# 현재 비공개 베타 개인정보처리방침 게시 준비 (내부 검토)
정식 가입 개방과 별개로 현재 처리에 대한 공개 필요성을 검토한다. 이 문서는 공개 방침이 아니다.

2026-12-26 재검토. [게시 점검표](beta-privacy-publication-gates.json)의 8개 항목은 모두 보류 상태다. 부분 검증을 승인 증거로 자동 승격하지 않는다.

| 점검 ID | 확인한 범위 | 남은 확인 |
|---|---|---|
| guest-logs | [검색 테스트](../tests/open-signup-lab/guest-search-source.test.mjs)로 main과 격리 브랜치의 가상 검색 일치·불일치, 점수 계산 중 fetch 호출 없음, 폼·요청 인수 소스 확인 | 실제 브라우저에서 홈·탐색 검색 후 URL·요청·저장소 검사. 호스팅의 IP·검색어 기록과 기간 별도 확인 |
| oauth-scope-and-basis | [v4](privacy-policy-review-v4-ko.md)에 Google 로그인 표시 항목과 인증·앱 저장 범위 구분 | 운영 프로젝트 일치, 최종 요청 scope, 처리 근거 확인. 전체 인증 URL·토큰 저장 금지 |
| optional-data-basis | v4의 선택 조건과 공고 저장 필드 대조. 회원 ID로 연결 | 선택 항목별 목적과 처리 근거, 입력 거부·설정 삭제 시 동작 검증 |
| provider-transfers | [공급자 검토표](provider-transfer-retention-review-ko.md)에 도쿄 기본 DB와 별도 로그 경로 구분 | 실제 계약별 수령자·연락처·국가·이전 항목과 방법·기간·근거·거부 절차 대조 |
| rights-channel | 업무 메일 송수신 확인, [합성 요청](../tests/open-signup-lab/rights-case-triage-test.py)으로 통지 실패·재시도 확인 | 본인·대리권 확인 및 안전한 전달, 법정 기한과 예외의 실제 운영 검증 |
| deletion-path | 지정 계정 탈퇴 이력, [가상 삭제](../tests/open-signup-lab/retention-erasure-test.py) 결과 불명확 시 종결 차단 | 일반 회원 탈퇴 및 대체 접수부터 결과 통지까지 검증 |
| retention-implementation | [운영 기준](privacy-retention-operations-ko.md) 및 가상 사본 5종, 예외 기한 만료 확인 | 메일·다운로드 사본의 실제 파기와 공급자 잔존 기록, 예외 만료 후 조치 확인 |
| effective-date-and-approval | [결정 기록](legal-publication-decisions-ko.md)상 보유·파기 기준과 내부 7일 목표 승인 | 최종 문안·시행일·게시 경로 승인. 가입 개방은 별도 결정 |

검색 검사는 Node에서 검색 모듈과 HTML 일부를 검사한다. 브라우저 실행 및 운영 로그 확인은 포함하지 않는다. 가상 요청 테스트는 실계정 조치를 수행하지 않는다.

기존 테스트 회원의 권리 행사와 비회원 검색은 유지한다. 확인되지 않은 사항을 사실로 게시하지 않는다. 신규 가입 개방, 비용, 운영 설정 변경 및 실제 데이터 처리 변경은 별도 승인 대상이다.
