# 개인정보 국외 이전 및 보유기간 고지 — 내부 검토 초안 (2026-12-23)

공개 전 확인 필요. 아래는 실제 운영 화면, 코드 및 공식 공급자 문서에 근거한 후보 고지이다. 확정되지 않은 국가·기간·처리 근거를 공개용 문서에 단정하지 않는다. 공급자 정책의 일반 설명과 실제 OPPORTUNE 적용 계약을 구분한다.

## 1. 이전 흐름과 대상
| 서비스 및 역할 후보 | 이전받는 자/공식 문의 | 항목·목적 | 국가·시기·방법 | 보유기간 |
| --- | --- | --- | --- | --- |
| Supabase 인증 및 DB 처리위탁·보관 | 일반 계약상 Supabase Pte. Ltd. (싱가포르), 지원/운영 Supabase, Inc. (미국); privacy@supabase.com (FAQ는 privacy@supabase.io도 안내) | 회원 ID, 이메일, Google 식별자/표시 이름/사진 URL, 인증 상태/일시/세션, 저장 공고, 선택 맞춤 조건, 운영 기록; 인증·저장·보안 | 확인된 기본 DB/Auth 리전 일본 도쿄; 공급자 FAQ상 EU 운영 로그, 싱가포르/미국 및 글로벌 지원 접근 가능. 가입·로그인·저장·조회·수정·삭제 요청 시 암호화 통신. 재위탁 법인과 구체 국가 및 계약 적용 확인 필요 | 활성 회원 및 기록은 삭제 요청 또는 탈퇴까지를 원칙으로 설계. 로그·내부 복구 사본·삭제 후 처리기간은 공급자 확인 필요 |
| Cloudflare 웹 호스팅·전송·보안 | Cloudflare, Inc. (공식 정책상 명칭); dpo@cloudflare.com | 접속 IP, HTTP 요청 및 기술적 정보, 보안 정보 등 가능한 처리 항목; 웹 전송·장애·보안 | 요청 시 HTTPS 및 글로벌 엣지 처리; 일반 정책상 미국·EEA 중심 저장 및 글로벌 접근, 실제 Worker 처리 국가 및 법인/재위탁 확인 필요 | Workers Observability OFF 확인; 다른 서비스 기록의 존재 및 보유기간 미확인 |
| Google 로그인 | Google LLC (공식 서비스 약관상 명칭); googlekrsupport@google.com | 로그인 요청, OAuth 인증 정보 및 기본 프로필 제공. Google→Supabase로 이메일, 이름, 사진 URL, 공급자 ID 등 반환 확인. Google 자체 처리와 OPPORTUNE의 이전을 구분 | 로그인 시 Google 인증 페이지로 이동 및 암호화 OAuth 교환; Google의 글로벌 서버 정책, 실제 국가 및 계약 역할 확인 필요 | Google 자체 보유정책 적용 범위 및 OPPORTUNE 수신 정보 보유기간을 구분. Google 계정 자체는 OPPORTUNE 탈퇴로 삭제되지 않음 |
| Google Gmail 문의 | Google LLC (일반 약관상 명칭); googlekrsupport@google.com | 문의 발신 주소, 내용 및 회신 기록; 고객 지원 및 권리 행사 | 이메일 송수신 시 Gmail 글로벌 인프라; 실제 수탁 관계·국가·계약 확인 필요 | 일반 문의 처리 완료 후 30일 삭제를 운영자 검토용으로 제안. 권리 행사·분쟁·법정 보존 필요 기록은 별도 근거 및 기간 검토. 자동 파기 미구현 |

## 2. 처리 근거 및 거부 절차 후보
- 개인정보 보호법 제28조의8 제1항제3호: 정보주체와의 계약 체결·이행에 필수적인 위탁·보관인지 항목별 검토한 뒤 제2항의 고지사항을 처리방침에 공개하거나 법정 방식으로 안내한다. 필요성·수탁자 역할이 확인되지 않으면 이 근거를 적용하지 않는다.
- 제1항제1호 별도 동의가 필요한 경우 항목, 국가, 시기·방법, 이전받는 자 및 연락처, 이용 목적과 보유기간, 거부 방법·절차·효과를 사전에 명확히 알리고 동의 기록을 보존한다. 선택 맞춤 정보의 수집·이용 근거와 국외 이전 근거를 각각 검토한다. 약관 동의와 일괄 처리하지 않는다.
- Google OAuth는 독립적인 인증 제공자의 처리 및 정보 수신 흐름을 검토한다. 모든 Google 서비스를 동일한 위탁 관계로 단정하지 않는다.
- 거부: 가입 전 필요한 이전 관련 안내와 해당하는 동의 여부를 선택할 수 있도록 설계. 필수 회원 인증 및 저장에 필요한 이전을 거부하면 회원 기능 제한 가능; 선택 정보 거부 시 일반 검색 및 불필요한 정보 없이 이용 가능한 기능 유지. Cloudflare 호스팅에서 발생하는 접속 처리에는 비회원도 포함되므로 비회원은 모든 이전을 거부할 수 있다고 약속하지 않는다. 이용 중지, 설정 삭제, 탈퇴 및 문의 경로를 각각 마련하고 안내한다.
- 권리 행사 문의: opportune.contact1223@gmail.com. 실제 수신/응답 및 대체 탈퇴 절차 검증 필요.

## 3. 보유·파기 정책 후보
회원 기본 정보: 탈퇴까지. 저장 공고: 개별 삭제 또는 탈퇴까지. 맞춤 조건: 수정/삭제 또는 탈퇴까지. 세션: 만료·로그아웃·탈퇴 처리에 따라 검증. 일반 고객 문의: 처리 완료 후 30일 제안(미승인). 로그, 법정 보존 기록, 보안 사고 및 권리 행사 대응 기록: 법적 필요성, 접근 제한, 보존 기한과 파기 절차 확인 후 별도 정의. 삭제된 정보가 복구 과정에서 다시 활성화되지 않도록 검증한다.
Supabase FAQ에 나오는 프로젝트 삭제 후 30일 및 운영자 Supabase 계정 폐쇄 후 최대 60일은 OPPORTUNE 개별 회원 탈퇴에 대한 보증이 아니다. Free 플랜 정기 백업 미제공과 감사 로그 DB 기록 OFF, Cloudflare Observability OFF는 확인되었으나 내부 복구 사본이나 별도 보안 로그가 없다는 뜻은 아니다.

## 4. OAuth 검증
현재 프론트엔드는 signInWithOAuth Google provider 및 redirectTo를 지정하고 별도 scopes를 명시하지 않는 것으로 기존 코드 검토에서 확인됨. Supabase Google 로그인 공식 문서와 Google OIDC 문서는 기본 인증/profile/email 범위를 설명한다. 실제 네트워크 요청 scope 및 Google Cloud 제한 범위 하단 확인은 아직 미완료. 테스트 회원 Auth Raw JSON으로 저장 항목은 확인했지만 요청 권한 전부를 확인한 것은 아님. OAuth URL 전체, 인증 코드, 토큰, state 또는 실제 회원 값은 기록하지 말고 scope 이름만 검증한다.

## 5. 공식 근거 및 출시 차단 항목
- 개인정보 보호법 제28조의8 (2026-09-11 시행): https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1029332483
- Supabase Data Residency and Transfers FAQ (2026-10-06): https://supabase.com/legal/privacy-resources/data-residency-and-transfers-faq
- Supabase DPA: https://supabase.com/legal/customer-resources/data-processing-addendum
- Supabase 재위탁 목록: https://supabase.com/legal/customer-resources/subprocessor-list
- Supabase 공식 문의: https://supabase.com/contact-us
- Supabase Google 로그인: https://supabase.com/docs/guides/auth/social-sign-in/auth-google
- Cloudflare 개인정보처리방침: https://www.cloudflare.com/privacypolicy/
- Cloudflare DPA: https://www.cloudflare.com/cloudflare-customer-dpa/
- Google 개인정보처리방침: https://policies.google.com/privacy?hl=ko
- Google 서비스 약관: https://policies.google.com/terms?hl=ko
- Google OIDC: https://developers.google.com/identity/openid-connect/openid-connect?hl=ko-KR

운영자 콘솔 공지상 2027-01-01부터 기존 Supabase 고객에게 변경 약관/DPA 적용; 구체 적용 계약과 버전 확인 필요. Cloudflare 공개 정책상 2027-01-15 개정 방침 시행 예정; 한국 부속방침 및 개정본을 실제 출시 시점에 재검토한다. 본 자료는 공급자 계약과 한국법 준수 확정, 법률 자문 또는 일반 회원 가입/탈퇴 활성화 승인이 아니다. 외부 문의 발송·로그 설정 변경·유료 전환 없음.
