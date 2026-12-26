# OPPORTUNE 외부 서비스 개인정보 처리 검토 (2026-12-23)

내부 검토 자료. 공개용 국외 이전 고지 또는 법률 검토 완료 문서가 아니다. 실제 프로젝트 설정과 계약 조건을 확인하기 전 공급자 역할, 법적 근거, 보유기간 및 이전 국가를 확정하지 않는다.

| 서비스 | 실제 서비스 용도 | 확인된 일반 공급자 정책 | 프로젝트별 확인 필요 |
| --- | --- | --- | --- |
| Supabase | Auth, 회원별 공고와 맞춤 조건 DB, 탈퇴 Edge Function | 선택 리전에서 기본 DB와 Auth 등 호스팅. 로그·지원·Edge Function 등 별도 지역 처리 가능. Free 플랜의 API/DB 로그 및 Auth 로그 표시 보유기간은 일반적으로 1일, 자동 백업은 가격표상 미포함. DB 내 Auth audit log는 별도 저장 가능하므로 1일 자동 파기라고 단정하지 않는다. | 실제 리전/플랜, audit log DB 저장, 백업, 함수 실행 지역, 계약 법인·수탁자·재위탁 및 연락처 |
| Cloudflare | Workers 및 웹 자산 호스팅 | 요청 로그에 IP·쿼리 등 포함 가능. 공식 Workers Logs 문서의 최대 보유기간 7일, 실제 수집·보존 설정은 별도 확인. 글로벌 처리 가능. | 실제 observability 활성화, 로그 필드·보유기간, 데이터 지역 제어 및 계약 법인·연락처 |
| Google | OAuth 로그인, 별도 Gmail 문의 창구 | OpenID Connect scope에 따라 이메일·기본 프로필 등 제공 가능. Google 정책상 글로벌 처리 가능. OAuth와 문의 Gmail의 역할·처리 근거를 각각 검토하며 모두 수탁자로 단정하지 않는다. | OAuth scope, 실제 Auth metadata 키, Gmail 보유/삭제 정책, 계약·서비스 제공 주체 및 정보 이전 방향 |

## 법적 검토
개인정보 보호법 제28조의8 국외 이전 근거 및 고지 사항: 이전 항목, 국가, 시기와 방법, 이전받는 자의 명칭·연락처, 목적 및 보유·이용 기간, 거부 방법 및 효과. 계약 체결·이행에 필요한 위탁·보관과 공개/고지 요건 또는 별도 동의 등 실제 상황에 맞는 근거를 검토하고 제3자 제공과 위탁을 구분한다. 외국 DPA나 GDPR 준수만으로 국내법상 적법성을 확정하지 않는다. 법 제26조, 제30조 및 시행령 관련 보호조치도 검토한다.

## 확인 순서 (읽기 전용)
1. [확인 완료: 2026-12-23 운영자 콘솔 화면] Supabase OPPORTUNE 프로젝트 Free 플랜, Production, Northeast Asia (Tokyo), ap-northeast-1. 조직 접근 가능 관리자 1명(Owner). 기본 DB 리전 확인이며 모든 처리 위치나 보존 설정이 확인된 것은 아니다. 콘솔 공지에 따르면 기존 사용자에 대한 새 Terms of Service 및 DPA 적용일은 2027-01-01이며 출시 전 변경본 확인 필요.
2. [일부 확인: 2026-12-23 운영자 콘솔 화면] Authentication → Audit Logs → Write audit logs to the database OFF. 신규 audit_log_entries DB 기록 설정 비활성화. 기존 행 존재 여부, 별도 Auth 서비스 로그의 실제 보유기간은 미확인. 2026-12-23 Database → Backups → Scheduled backups 운영자 화면에서 Free 플랜에 프로젝트 정기 백업 미포함, Pro는 최대 7일 제공 확인. 현재 사용자 이용 가능 정기 백업 없음. 공급자 내부 복구 사본, 수동 백업 및 기타 복구 설정은 미확인. 출시 전 백업·복구 정책과 삭제된 개인정보의 복원 방지 절차를 검토한다. 설정 변경 없음. 실제 고객 식별자나 토큰을 공개하지 않는다.
3. [설정 확인: 운영자 제공 콘솔 화면] Workers & Pages → opportune → Observability: Workers Free, Workers Observability is Disabled. 화면 안내 무료 Observability 한도 0.5 GB/day (활성화 시). 현재 해당 기능의 이벤트 수집 비활성화. 별도 공급자 네트워크·보안·운영 기록, 과거 기록 및 실제 보유기간은 미확인. 설정 변경 없음.
4. [일부 확인: 운영자 제공 Google Cloud 콘솔 화면] My First Project → Clients에 OPPORTUNE web (웹 애플리케이션, 2026-12-22 생성) 존재. Data Access 화면상 민감하지 않은 범위 및 민감한 범위에 등록 행 없음. 제한된 범위 하단 및 실제 OAuth 요청 scope는 미확인. 운영자 제공 테스트 회원 Auth Raw JSON 화면에서 실제 저장 항목 확인: id, email, created_at, confirmed_at, last_sign_in_at, 계정 상태 관련 필드, raw_app_meta_data의 provider/providers, raw_user_meta_data의 iss, sub, name, email, picture, full_name, avatar_url, provider_id, email_verified, phone_verified. 해당 표본의 phone은 null이며 생년월일은 보이는 범위에 없음. 프로필 사진 URL과 표시 이름이 Auth에 저장됨. 표본의 실제 값은 기록하지 않으며 모든 사용자·토큰·로그 저장 범위를 검증한 것은 아니다. 클라이언트와 Supabase의 정확한 연결 여부는 별도 검증 필요. 문의 Gmail 처리 절차도 미확인. 설정 변경 없음.
5. 실제 계약 주체, 재위탁·이전 위치, 연락처·이전 근거·보유기간을 확정한 후 공개용 고지 작성.

## 공식 자료 (2026-12-23 확인)
- https://supabase.com/legal/privacy-resources/data-residency-and-transfers-faq
- https://supabase.com/legal/customer-resources/data-processing-addendum
- https://supabase.com/docs/guides/platform/regions
- https://supabase.com/pricing
- https://supabase.com/docs/guides/auth/audit-logs
- https://www.cloudflare.com/cloudflare-customer-dpa/
- https://developers.cloudflare.com/workers/observability/logs/workers-logs/
- https://developers.cloudflare.com/observability/pricing/
- https://developers.google.com/identity/openid-connect/openid-connect
- https://developers.google.com/identity/protocols/oauth2/policies
- https://policies.google.com/privacy
- https://www.law.go.kr/LSW/lsLinkCommonInfo.do?lsJoLnkSeq=1029332483

현재 회원 기능 테스트 범위와 삭제 제한을 유지한다. 비용 발생 설정, 로그 활성화, 리전 변경, 신규 서비스 가입은 하지 않는다.
