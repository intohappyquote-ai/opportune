# 실제 연령 확인 수단 도입 결정 — 2026-12-26
상태: 운영자 검토용. 특정 공급자 채택, 계약, 비용, 추가 수집, 공개 가입 승인 아님.

## 최신 기술 증거
- 실제 Auth 이메일 신규가입 제한 및 기존 로그인 유지: https://github.com/intohappyquote-ai/opportune/actions/runs/51869998372
- 고정 upstream Google callback (가상 Google 응답) 4개 성공: https://github.com/intohappyquote-ai/opportune/actions/runs/51870272475
- 실제 Auth before-create hook이 미확인/조작된 연령 주장 및 누락 Hook에서 신규 계정을 차단하고 기존 로그인을 유지: https://github.com/intohappyquote-ai/opportune/actions/runs/51870722003 (이메일 경로).
- Google callback의 공급자 subject/issuer shape 시험: https://github.com/intohappyquote-ai/opportune/actions/runs/51871141874 (작성 시 실행 중). legacy userinfo fixture, 실제 Google ID token이나 독립 연령 증거 아님.

## 공급자 조사 결과
| 후보 | 확인된 사실 | 도입 판단 |
| --- | --- | --- |
| 기존 Google OAuth | 현재 앱은 기본 Google OAuth만 사용. People API 생일은 별도 권한이 필요한 정보이고 부분 날짜/사용자 입력 등 검증 수준이 불명확함 | 독립 연령 증거로 승인하지 않음. 생일 권한 추가 금지 |
| 카카오 로그인/싱크 | 생일·출생연도는 사용자 변경 가능. 14세 이상 동의는 확인된 미달 계정 제한 기능이며 미인증 계정까지 연령 증명하지 않음 | 새 로그인 제공자/CI 수집으로 우회하지 않음 |
| 포트원 V2 / 본인확인기관 | 서버 REST API로 VERIFIED 인증 결과 및 birthDate 조회 가능. 단독 본인인증도 PG 계약 필요 | 기술 후보만. 비용, 개인 운영자 계약 자격, 적용 채널, 필요 정보, 보존/파기, 실제 심사 및 계약 미확정 |
| 기존 제한 베타 | 현재 Google 테스트 계정 제한과 가입 차단 기반, 연령 자기 확인은 독립 증거가 아님 | 기존 운영 범위 유지. 일반 공개 대체 아님 |

출처(2026-12-26 확인):
- https://developers.google.com/people/api/rest/v1/people
- https://developers.google.com/health/profile (People API 생일 scope 설명)
- https://devtalk.kakao.com/t/ci/153040
- https://devtalk.kakao.com/t/topic/152351
- https://developers.portone.io/opi/ko/extra/identity-verification/readme-v2
- https://help.portone.io/category/service/identity-verification
- https://developers.portone.io/api/rest-v2/identityVerification

## 연동 계약의 필수 수용 조건 (공급자 독립)
1. 가입 전에 별도의 서버 통제 흐름에서 Google 계정 subject와 issuer/audience를 검증하고, 예측 불가능한 단기 세션·nonce/state를 생성한다. 실제 pre-auth Google 경로 및 운영 Hook의 신뢰 경계가 확인되기 전 활성화 금지.
2. 인증 시도 식별자는 서버가 생성하고 해당 세션에 결속한다. 브라우저 성공 콜백이나 제출한 생일을 신뢰하지 않는다. 공급자의 서버 조회, 성공 상태, 요청 ID, 올바른 채널/상점 및 요청 시각·유효기간을 검증한다. 타인의 인증 완료 ID 재사용·동시 사용·타 세션 이동을 막는다.
3. 서버가 검증된 완전한 생년월일을 기준 시각의 한국 민사 날짜로 비교하여 만 14세 여부를 판단한다. 생일 미도래·누락·미래 날짜·잘못된 날짜는 허용하지 않는다. 윤일 등 경계 정책을 별도 확인. 결과는 필요 최소한의 연령 기준 충족 여부, 검증 방식/버전, 시간, 승인된 신뢰 주체 결속 및 상태로 축소한다. 원본 인증 응답·CI·DI·전화번호·생년월일을 기본 로그나 공개 저장소에 남기지 않는다. 실제 보존 범위와 법적 근거는 승인 후 확정.
4. 타인 명의 본인확인과 Google 계정의 결속이 동일인 보증이라고 단정하지 않는다. 계정 소유 및 인증 결과를 같은 신뢰 세션에 묶고 남는 대리인/차용 인증 위험을 평가한다.
5. Hook에서 확인된 공급자 주체와 승인 레코드의 일치, 만료, 미사용 상태를 서버에서 검사한다. Hook/계정 생성 트랜잭션 분리, 다른 가입/연결 경로 및 실패 복구를 검증하기 전 긍정 승인 경로는 활성화하지 않는다.
6. 실패·취소·시간초과·공급자 장애 시 신규 계정은 생성하지 않는다. 기존 회원 및 비회원 검색 유지. 일반 공개와 운영 DB/인증 설정 변경은 별도 승인.

## 운영자 결정 필요
현재 비용 없는 독립적 연령 증명 수단을 확인하지 못했다. (모든 무료 수단이 존재하지 않는다는 결론은 아님.) 비용 없이 제한 베타 유지와, 계약 자격·비용을 먼저 확인한 후 독립 본인확인 도입 검토가 가능한 선택지다. 무료 범위 유지 중에는 계약/신규 리소스/키/실제 API 호출을 하지 않는다. 법률상 자기 확인의 충분성이나 외부 인증의 필수 여부는 단정하지 않는다. 같은 차단 시제품을 반복 추가하지 않고 실제 결속 경계와 승인 결정을 우선한다.
