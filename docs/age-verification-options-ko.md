# 가입 연령 확인 수단 비교 (2026-12-23, 승인 전 검토안)

기존 정책: 만 14세 이상만 회원 가입, 미만은 비회원 공고 검색/열람. 무료 비공개 베타 유지. 운영자 보고에 따라 업무용 이메일 발송/수신/회신 시험 완료. 계정 보안/대체 요청 경로는 별도 미검증.

## 법적·기술적 전제
개인정보 보호법 제22조의2는 만 14세 미만 아동에 대해 법률상 동의가 필요한 개인정보 처리 시 법정대리인 동의 및 확인을 요구한다. 이 조항 자체가 모든 서비스에 휴대전화 본인확인을 의무화한다는 뜻은 아니다. 단순 자가진술만으로 OPPORTUNE의 연령 제한을 충분히 이행하는지는 별도 검토가 필요하다. 연령 확인을 위해 불필요한 생년월일, 주민등록번호, 신분증 사본을 수집하지 않는다.
- https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1029334761
- https://www.law.go.kr/LSW/lsInfoP.do?lsId=011357

## 선택지
| 방법 | 비용 및 범위 | 한계 |
|---|---|---|
| 기존 초대형 베타 + 가입 전 연령 자기 확인 + 서버 승인 목록 | 기존 구성 내 추가 외부 인증료 없는 설계 후보. 미확인/미달/비초대 신규 계정 거절, 정확한 생년월일 저장하지 않음 | 자기 확인은 실제 연령 증명이 아니다. 허위 진술을 막지 못하며 일반 공개의 충분조건으로 삼지 않는다. 실제 OAuth 신뢰 주체 연결과 Hook 경로는 아직 미검증 |
| Google People API 생일 정보 | 별도 OAuth 권한 및 개인정보 처리 검토, 실제 비용/쿼터 확인 필요 | 기본 Google 로그인으로 생년월일이 제공된다고 볼 수 없음. 부분 생일 또는 사용자가 입력한 값은 독립 검증된 연령 증명이 아님. 한국 Google 계정 자기 관리 기준 14세 이상도 보호자 관리 계정/Workspace 예외 때문에 가입 증명이 아님 |
| 외부 본인확인(휴대전화/PASS 등) | 인증기관/중개사 계약 및 실제 단가, 사업자 자격·테스트 조건 확인 필요 | 추가 비용, 정보 처리 및 연동 부담. 반환 생년월일과 실제 Google 주체의 연결을 검증해야 함. 현재 계약·도입 승인 없음 |

Google 자료: https://developers.google.com/identity/openid-connect/reference ; https://developers.google.com/people/api/rest/v1/people/get ; https://developers.google.com/people/api/rest/v1/people ; https://support.google.com/accounts/answer/1350409
외부 계약 예시: https://help.portone.io/category/service/identity-verification

## 권장 결정안 (미승인)
무료 비공개 베타에서는 기존 테스트 회원을 유지하고 신규 공개 가입을 계속 금지한다. 초대된 회원에 한해 연령 자기 확인 및 서버 사전 승인 검사를 사용하는 격리 시험 설계를 제안한다. 실제 연령 증명이라고 표시하지 않는다. 일반 공개 전에 법률 검토와 적정 연령 확인 수단의 별도 승인 필요. 생년월일 API나 유료 인증 연동은 하지 않는다.

Supabase Before User Created Hook은 Free에서 제공되며 신규 사용자 생성 전에 오류 응답으로 생성을 막는 기능이 있다. 그러나 Hook이 신뢰 가능한 공급자 식별자와 연령 확인 결과를 자동으로 제공하지 않는다. Hook의 실제 입력, 최초 가입·재로그인·계정 연결, 서버 전용 승인 기록, 실패 시 예약 재사용/복구, 원자적 처리 가능성을 격리 환경에서 검증해야 한다. 브라우저 user_metadata, 이메일 문자열 또는 URL 파라미터를 권한 증거로 신뢰하지 않는다. 운영 Hook·DB 변경 및 신규 프로젝트는 별도 승인 전 금지.
- https://supabase.com/docs/guides/auth/auth-hooks
- https://supabase.com/docs/guides/auth/auth-hooks/before-user-created-hook

다음: 운영자가 비공개 베타 한정 설계안을 명시적으로 승인하면 실제 운영 변경 없이 격리 테스트 계획을 작성한다. 승인 대기 중 기존 공개 검색/회원 기능 회귀 검토 등 독립 작업만 진행. 시간별 작업은 최신 head/CI 확인 및 동일 인수인계 기준 적용.
